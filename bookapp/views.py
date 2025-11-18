from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated, AllowAny, IsAdminUser
from rest_framework.views import APIView
from django.shortcuts import get_object_or_404
from django.db.models import Q
from .models import Topic, Quiz, UserProgress
from .serializers import (
    TopicSerializer, QuizSerializer, UserProgressSerializer,
    QuizSubmissionSerializer
)
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.contrib.auth import authenticate
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework.permissions import AllowAny, IsAuthenticated
from django.contrib.auth.models import User
from django.contrib.auth import login, logout
from .serializers import RegisterSerializer

from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import AllowAny
from django.shortcuts import get_object_or_404
# .models va .serializers sizning loyihangizga mos bo'lishi kerak
from .models import Topic, UserProgress
from .serializers import TopicSerializer, UserProgressSerializer


class TopicViewSet(viewsets.ReadOnlyModelViewSet):
    """
    ViewSet for viewing topics.
    Public endpoint - no authentication required for listing and retrieving.
    """
    queryset = Topic.objects.all()
    serializer_class = TopicSerializer
    permission_classes = [AllowAny]  # Public access

    def get_queryset(self):
        """Return topics ordered by order field"""
        return Topic.objects.all().order_by('order')

    def get_serializer_context(self):
        """Add request to serializer context for URL building"""
        context = super().get_serializer_context()
        context['request'] = self.request
        return context

    
    def retrieve(self, request, pk=None):
        """
        GET /api/topics/{id}/ manzilida detalni va foydalanuvchi progressini qaytaradi.
        """
        topic = self.get_object()
        serializer = self.get_serializer(topic)

        # Foydalanuvchi progressini olish (agar autentifikatsiya qilingan bo'lsa)
        user_progress = None
        if request.user.is_authenticated:
            try:
                # Agar progress allaqachon mavjud bo'lsa
                progress = UserProgress.objects.get(
                    user=request.user,
                    topic=topic
                )
                user_progress = UserProgressSerializer(progress).data
            except UserProgress.DoesNotExist:
                # Agar progress hali yaratilmagan bo'lsa
                user_progress = {
                    'video_watched': False,
                    'score': 0,
                    'is_completed': False,
                }

        response_data = serializer.data
        # Natijaga 'user_progress' maydonini qo'shamiz
        response_data['user_progress'] = user_progress

        return Response(response_data)

    # -------------------------------------------------------------------

    @action(detail=True, methods=['get'], permission_classes=[AllowAny])
    def detail_with_progress(self, request, pk=None):
        """
        Bu metod o'z joyida qoladi, lekin endi retrieve metodi bilan deyarli bir xil ishlaydi.
        Ushbu metodning URL manzili: /api/topics/{id}/detail_with_progress/
        """

        return self.retrieve(request, pk)

class UserProgressViewSet(viewsets.ModelViewSet):
    """
    ViewSet for managing user progress.
    Users can only access their own progress.
    """
    serializer_class = UserProgressSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        """Return only current user's progress"""
        return UserProgress.objects.filter(user=self.request.user)

    def perform_create(self, serializer):
        """Set user to current user when creating progress"""
        serializer.save(user=self.request.user)

    def _is_topic_unlocked(self, topic):
        """Check if a topic is unlocked for the current user"""
        # First topic is always unlocked
        if topic.order == 1:
            return True
        
        # Check if previous topic is completed
        previous_topic = Topic.objects.filter(order=topic.order - 1).first()
        if not previous_topic:
            return True
        
        try:
            previous_progress = UserProgress.objects.get(
                user=self.request.user,
                topic=previous_topic
            )
            return previous_progress.is_completed
        except UserProgress.DoesNotExist:
            return False

    @action(detail=False, methods=['post'], url_path='topic/(?P<topic_id>[^/.]+)/video-watched')
    def mark_video_watched(self, request, topic_id=None):
        """
        Mark video as watched for a specific topic.
        POST /api/progress/topic/<topic_id>/video-watched/
        """
        topic = get_object_or_404(Topic, pk=topic_id)
        
        # Check if topic is unlocked
        if not self._is_topic_unlocked(topic):
            return Response(
                {'error': 'You must complete the previous topic before accessing this one.'},
                status=status.HTTP_403_FORBIDDEN
            )
        
        # Get or create user progress
        progress, created = UserProgress.objects.get_or_create(
            user=request.user,
            topic=topic,
            defaults={'video_watched': True}
        )
        
        if not created:
            progress.video_watched = True
            progress.save()

        # Check if next topic is unlocked
        next_topic = Topic.objects.filter(order=topic.order + 1).first()
        next_unlocked = False
        if next_topic:
            next_unlocked = progress.is_completed

        serializer = UserProgressSerializer(progress)
        return Response({
            'progress': serializer.data,
            'next_topic_unlocked': next_unlocked,
            'message': 'Video marked as watched'
        }, status=status.HTTP_200_OK)

    @action(detail=False, methods=['post'], url_path='topic/(?P<topic_id>[^/.]+)/submit-quiz')
    def submit_quiz(self, request, topic_id=None):
        """
        Submit quiz answers for a specific topic.
        POST /api/progress/topic/<topic_id>/submit-quiz/
        Body: {"answers": [0, 1, 2, ...]}
        Returns: user score, whether passed, whether next topic unlocked
        """
        topic = get_object_or_404(Topic, pk=topic_id)
        
        # Check if topic is unlocked
        if not self._is_topic_unlocked(topic):
            return Response(
                {'error': 'You must complete the previous topic before accessing this one.'},
                status=status.HTTP_403_FORBIDDEN
            )
        
        # Validate submission data
        submission_serializer = QuizSubmissionSerializer(data=request.data)
        if not submission_serializer.is_valid():
            return Response(
                submission_serializer.errors,
                status=status.HTTP_400_BAD_REQUEST
            )

        answers = submission_serializer.validated_data['answers']
        
        # Get all quizzes for this topic
        quizzes = Quiz.objects.filter(topic=topic).order_by('id')
        
        if not quizzes.exists():
            return Response(
                {'error': 'No quizzes found for this topic'},
                status=status.HTTP_404_NOT_FOUND
            )

        if len(answers) != quizzes.count():
            return Response(
                {'error': f'Expected {quizzes.count()} answers, got {len(answers)}'},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Calculate score
        correct_count = 0
        quiz_results = []
        
        for i, quiz in enumerate(quizzes):
            user_answer = answers[i] if i < len(answers) else None
            is_correct = user_answer == quiz.correct_answer
            if is_correct:
                correct_count += 1
            
            quiz_results.append({
                'question_id': quiz.id,
                'question': quiz.question_text,
                'user_answer': user_answer,
                'correct_answer': quiz.correct_answer,
                'is_correct': is_correct
            })

        # Calculate percentage score
        total_questions = quizzes.count()
        score = int((correct_count / total_questions) * 100) if total_questions > 0 else 0
        passed = score >= 60

        # Get or create user progress
        progress, created = UserProgress.objects.get_or_create(
            user=request.user,
            topic=topic,
            defaults={'score': score}
        )
        
        if not created:
            progress.score = score
            progress.save()  # This will auto-update is_completed

        # Check if next topic is unlocked
        next_topic = Topic.objects.filter(order=topic.order + 1).first()
        next_unlocked = progress.is_completed

        return Response({
            'score': score,
            'passed': passed,
            'correct_answers': correct_count,
            'total_questions': total_questions,
            'quiz_results': quiz_results,
            'next_topic_unlocked': next_unlocked,
            'progress': UserProgressSerializer(progress).data,
            'message': 'Quiz submitted successfully' if passed else 'Quiz failed. Score must be 60% or higher to unlock next topic.'
        }, status=status.HTTP_200_OK)


class QuizViewSet(viewsets.ReadOnlyModelViewSet):
    """
    ViewSet for viewing quizzes.
    Public access for listing, but questions don't show correct answers.
    """
    queryset = Quiz.objects.all()
    serializer_class = QuizSerializer
    permission_classes = [AllowAny]

    def get_serializer_class(self):
        """Return serializer without correct_answer for non-admin users"""
        if self.action == 'list' or self.action == 'retrieve':
            # For public access, don't show correct answer
            class PublicQuizSerializer(QuizSerializer):
                class Meta(QuizSerializer.Meta):
                    fields = ['id', 'question_text', 'options']
            
            return PublicQuizSerializer
        return QuizSerializer
class RegisterView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        if serializer.is_valid():
            user = serializer.save()
            refresh = RefreshToken.for_user(user)
            return Response({
                "user_id": user.id,
                "username": user.username,
                "access": str(refresh.access_token),
                "refresh": str(refresh),
                "message": "User registered successfully"
            }, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

# LOGIN
class LoginView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        username = request.data.get('username')
        password = request.data.get('password')

        if not username or not password:
            return Response({"error": "Username and password required"}, status=status.HTTP_400_BAD_REQUEST)

        user = authenticate(request, username=username, password=password)
        if user:
            login(request, user)
            refresh = RefreshToken.for_user(user)
            return Response({
                "user_id": user.id,
                "username": user.username,
                "access": str(refresh.access_token),
                "refresh": str(refresh),
                "message": "Login successful"
            }, status=status.HTTP_200_OK)
        else:
            return Response({"error": "Invalid credentials"}, status=status.HTTP_401_UNAUTHORIZED)

# LOGOUT
class LogoutView(APIView):
    permission_classes = [AllowAny]  # access token shart emas

    def post(self, request):
        refresh_token = request.data.get('refresh')
        try:
            token = RefreshToken(refresh_token)
            token.blacklist()
        except Exception:
            return Response({"error": "Invalid refresh token"}, status=status.HTTP_400_BAD_REQUEST)
        return Response({"message": "Logout successful"}, status=status.HTTP_200_OK)
class UserCountView(APIView):
    permission_classes = [AllowAny]  # Bu endpointni hamma ko‘ra oladi

    def get(self, request):
        user_count = User.objects.count()
        return Response({
            "user_count": user_count
        }, status=status.HTTP_200_OK)



