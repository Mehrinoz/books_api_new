from django.contrib import admin
from django.forms import TextInput, Select
from django.db import models
from .models import Topic, Quiz, UserProgress
from .forms import QuizAdminForm


class QuizInline(admin.TabularInline):
    """Inline admin for Quiz model"""
    model = Quiz
    form = QuizAdminForm
    extra = 1
    fields = ['question_text', 'option_1', 'option_2', 'option_3', 'option_4', 'correct_answer']
    exclude = ['options']
    verbose_name = 'Test Savoli'
    verbose_name_plural = 'Test Savollari'


@admin.register(Topic)
class TopicAdmin(admin.ModelAdmin):
    """Admin interface for Topic model"""
    list_display = ['order', 'title', 'has_video', 'created_at']
    list_filter = ['created_at', 'updated_at']
    search_fields = ['title', 'description']
    ordering = ['order']
    inlines = [QuizInline]
    
    fieldsets = (
        ('Basic Information', {
            'fields': ('title', 'description', 'order')
        }),
        ('Content', {
            'fields': ('pdf_file', 'video_file', 'video_url'),
            'description': 'Upload a video file OR provide a video URL (e.g., YouTube, Vimeo)'
        }),
    )

    def has_video(self, obj):
        """Display whether topic has video"""
        return obj.has_video
    has_video.boolean = True
    has_video.short_description = 'Has Video'


@admin.register(Quiz)
class QuizAdmin(admin.ModelAdmin):
    """Admin interface for Quiz model"""
    form = QuizAdminForm
    exclude = ['options']
    list_display = ['id', 'topic', 'question_text_short', 'correct_answer_display', 'created_at']
    list_filter = ['topic', 'created_at']
    search_fields = ['question_text', 'topic__title']
    ordering = ['topic__order', 'id']
    
    fieldsets = (
        ('Savol', {
            'fields': ('topic', 'question_text'),
            'description': 'Test savolini kiriting'
        }),
        ('Variantlar (4 ta variant bo\'lishi shart)', {
            'fields': ('option_1', 'option_2', 'option_3', 'option_4'),
            'description': 'Har bir savol uchun aniq 4 ta variant kiriting'
        }),
        ('To\'g\'ri javob', {
            'fields': ('correct_answer',),
            'description': 'Qaysi variant to\'g\'ri ekanligini tanlang (1, 2, 3 yoki 4)'
        }),
    )

    def question_text_short(self, obj):
        """Display shortened question text"""
        return obj.question_text[:50] + '...' if len(obj.question_text) > 50 else obj.question_text
    question_text_short.short_description = 'Savol'

    def correct_answer_display(self, obj):
        """Display correct answer as Variant number"""
        if obj.options and 0 <= obj.correct_answer < len(obj.options):
            return f'Variant {obj.correct_answer + 1}'
        return f'Indeks {obj.correct_answer}'
    correct_answer_display.short_description = 'To\'g\'ri javob'

    def save_model(self, request, obj, form, change):
        """Save is handled by the form"""
        form.save(commit=True)


@admin.register(UserProgress)
class UserProgressAdmin(admin.ModelAdmin):
    """Admin interface for UserProgress model"""
    list_display = ['user', 'topic', 'video_watched', 'score', 'is_completed', 'updated_at']
    list_filter = ['is_completed', 'video_watched', 'topic', 'created_at']
    search_fields = ['user__username', 'user__email', 'topic__title']
    readonly_fields = ['created_at', 'updated_at']
    ordering = ['topic__order', 'user__username']
    
    fieldsets = (
        ('User & Topic', {
            'fields': ('user', 'topic')
        }),
        ('Progress', {
            'fields': ('video_watched', 'score', 'is_completed')
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )

    def get_queryset(self, request):
        """Optimize queryset with select_related"""
        qs = super().get_queryset(request)
        return qs.select_related('user', 'topic')
