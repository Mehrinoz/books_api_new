from rest_framework import serializers
from django.contrib.auth.models import User
from .models import Topic, Quiz, UserProgress
from rest_framework import serializers
from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password

class QuizSerializer(serializers.ModelSerializer):
    """Serializer for Quiz model"""
    class Meta:
        model = Quiz
        fields = ['id', 'question_text', 'options', 'correct_answer']
        read_only_fields = ['id']

    def validate(self, data):
        """Validate that there are exactly 4 options and correct_answer is valid"""
        options = data.get('options', [])
        correct_answer = data.get('correct_answer')
        
        if not options:
            raise serializers.ValidationError({
                'options': 'Kamida 4 ta variant bo\'lishi kerak!'
            })
        
        if not isinstance(options, list):
            raise serializers.ValidationError({
                'options': 'Variantlar ro\'yxat ko\'rinishida bo\'lishi kerak!'
            })
        
        if len(options) != 4:
            raise serializers.ValidationError({
                'options': f'Aniq 4 ta variant bo\'lishi kerak! Hozir {len(options)} ta variant mavjud.'
            })
        
        # Check for empty options
        if any(not str(opt).strip() for opt in options):
            raise serializers.ValidationError({
                'options': 'Barcha variantlar to\'ldirilishi kerak!'
            })
        
        if correct_answer is not None:
            if correct_answer < 0 or correct_answer >= 4:
                raise serializers.ValidationError({
                    'correct_answer': f'To\'g\'ri javob indeksi 0 dan 3 gacha bo\'lishi kerak! (0=Variant 1, 1=Variant 2, 2=Variant 3, 3=Variant 4)'
                })
        
        return data


class TopicSerializer(serializers.ModelSerializer):
    """Serializer for Topic model with user progress"""
    quizzes = QuizSerializer(many=True, read_only=True)
    user_completed = serializers.SerializerMethodField()
    user_progress = serializers.SerializerMethodField()
    pdf_file_url = serializers.SerializerMethodField()
    video_file_url = serializers.SerializerMethodField()
    is_unlocked = serializers.SerializerMethodField()

    class Meta:
        model = Topic
        fields = [
            'id', 'title', 'description', 'pdf_file_url', 'video_file_url',
            'video_url', 'order', 'quizzes', 'user_completed', 'user_progress',
            'is_unlocked', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']

    def get_pdf_file_url(self, obj):
        """Return full URL for PDF file"""
        if obj.pdf_file:
            request = self.context.get('request')
            if request:
                return request.build_absolute_uri(obj.pdf_file.url)
            return obj.pdf_file.url
        return None

    def get_video_file_url(self, obj):
        """Return full URL for video file"""
        if obj.video_file:
            request = self.context.get('request')
            if request:
                return request.build_absolute_uri(obj.video_file.url)
            return obj.video_file.url
        return None

    def get_user_completed(self, obj):
        """Check if current user has completed this topic"""
        request = self.context.get('request')
        if request and request.user.is_authenticated:
            try:
                progress = UserProgress.objects.get(user=request.user, topic=obj)
                return progress.is_completed
            except UserProgress.DoesNotExist:
                return False
        return False

    def get_user_progress(self, obj):
        """Get user's progress for this topic"""
        request = self.context.get('request')
        if request and request.user.is_authenticated:
            try:
                progress = UserProgress.objects.get(user=request.user, topic=obj)
                return {
                    'video_watched': progress.video_watched,
                    'score': progress.score,
                    'is_completed': progress.is_completed,
                }
            except UserProgress.DoesNotExist:
                return {
                    'video_watched': False,
                    'score': 0,
                    'is_completed': False,
                }
        return None

    def get_is_unlocked(self, obj):
        """Check if topic is unlocked for current user"""
        request = self.context.get('request')
        if not request or not request.user.is_authenticated:
            # First topic is always unlocked
            return obj.order == 1

        # First topic is always unlocked
        if obj.order == 1:
            return True

        # Check if previous topic is completed
        previous_topic = Topic.objects.filter(order=obj.order - 1).first()
        if not previous_topic:
            return True

        try:
            previous_progress = UserProgress.objects.get(
                user=request.user,
                topic=previous_topic
            )
            return previous_progress.is_completed
        except UserProgress.DoesNotExist:
            return False


class UserProgressSerializer(serializers.ModelSerializer):
    """Serializer for UserProgress model"""
    topic_title = serializers.CharField(source='topic.title', read_only=True)
    topic_order = serializers.IntegerField(source='topic.order', read_only=True)

    class Meta:
        model = UserProgress
        fields = [
            'id', 'user', 'topic', 'topic_title', 'topic_order',
            'video_watched', 'score', 'is_completed', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'user', 'created_at', 'updated_at']


class QuizSubmissionSerializer(serializers.Serializer):
    """Serializer for quiz submission"""
    answers = serializers.ListField(
        child=serializers.IntegerField(),
        help_text="List of answer indices for each quiz question"
    )

    def validate_answers(self, value):
        """Validate that answers list is not empty"""
        if not value:
            raise serializers.ValidationError("Answers list cannot be empty")
        return value

class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, required=True, validators=[validate_password])
    password2 = serializers.CharField(write_only=True, required=True)  # confirm password

    class Meta:
        model = User
        fields = ('username', 'email', 'password', 'password2')

    def validate(self, attrs):
        if attrs['password'] != attrs['password2']:
            raise serializers.ValidationError({"password": "Password fields didn't match."})
        return attrs

    def create(self, validated_data):
        user = User.objects.create(
            username=validated_data['username'],
            email=validated_data['email']
        )
        user.set_password(validated_data['password'])
        user.save()
        return user
