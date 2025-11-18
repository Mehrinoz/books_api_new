from django.db import models
from django.contrib.auth.models import User
from django.core.validators import MinValueValidator, MaxValueValidator


class Topic(models.Model):
    """Model representing a learning topic/lesson"""
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True, null=True)
    pdf_file = models.FileField(upload_to='pdfs/')
    video_file = models.FileField(upload_to='videos/', blank=True, null=True)
    video_url = models.URLField(blank=True, null=True, help_text="External video URL (YouTube, Vimeo, etc.)")
    order = models.IntegerField(unique=True, help_text="Order of the lesson in the sequence")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['order']
        verbose_name = 'Topic'
        verbose_name_plural = 'Topics'

    def __str__(self):
        return f"{self.order}. {self.title}"

    @property
    def has_video(self):
        """Check if topic has either video file or video URL"""
        return bool(self.video_file or self.video_url)


class Quiz(models.Model):
    """Model representing a quiz for a topic"""
    topic = models.ForeignKey(Topic, on_delete=models.CASCADE, related_name='quizzes')
    question_text = models.TextField()
    options = models.JSONField(help_text="List of answer options, e.g. ['Option A', 'Option B', 'Option C', 'Option D']")
    correct_answer = models.IntegerField(
        validators=[MinValueValidator(0)],
        help_text="Index of the correct answer in the options array (0-based)"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Quiz'
        verbose_name_plural = 'Quizzes'

    def __str__(self):
        return f"Quiz for {self.topic.title}: {self.question_text[:50]}"

    def clean(self):
        from django.core.exceptions import ValidationError

        # Inline form qo‘shilganda options hali bo‘sh bo‘ladi → xato qaytarmaymiz
        if not self.options:
            return

        if not isinstance(self.options, list):
            raise ValidationError({
                'options': 'Variantlar ro‘yxat ko‘rinishida bo‘lishi kerak!'
            })

        if len(self.options) != 4:
            raise ValidationError({
                'options': f'Aniq 4 ta variant bo‘lishi kerak! Hozir {len(self.options)} ta variant mavjud.'
            })

        if any(not str(opt).strip() for opt in self.options):
            raise ValidationError({
                'options': 'Barcha variantlar to‘ldirilishi kerak!'
            })

        if self.correct_answer < 0 or self.correct_answer >= 4:
            raise ValidationError({
                'correct_answer': 'To‘g‘ri javob indeks 0–3 oralig‘ida bo‘lishi kerak!'
            })


class UserProgress(models.Model):
    """Model tracking user's progress through topics"""
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='progress')
    topic = models.ForeignKey(Topic, on_delete=models.CASCADE, related_name='user_progress')
    video_watched = models.BooleanField(default=False)
    score = models.IntegerField(
        default=0,
        validators=[MinValueValidator(0), MaxValueValidator(100)],
        help_text="Quiz score as percentage (0-100)"
    )
    is_completed = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ['user', 'topic']
        verbose_name = 'User Progress'
        verbose_name_plural = 'User Progress'
        ordering = ['topic__order']

    def __str__(self):
        return f"{self.user.username} - {self.topic.title}"

    def can_access_next_topic(self):
        """Check if user can access the next topic"""
        return self.video_watched and self.score >= 60

    def save(self, *args, **kwargs):
        """Auto-update is_completed based on video_watched and score"""
        self.is_completed = self.can_access_next_topic()
        super().save(*args, **kwargs)
