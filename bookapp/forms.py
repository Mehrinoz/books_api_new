from django import forms
from .models import Quiz


class QuizAdminForm(forms.ModelForm):
    """Custom form for Quiz admin with 4 separate option fields"""
    option_1 = forms.CharField(
        label='Variant 1',
        max_length=500,
        required=True,
        widget=forms.TextInput(attrs={'class': 'vTextField', 'style': 'width: 100%;'})
    )
    option_2 = forms.CharField(
        label='Variant 2',
        max_length=500,
        required=True,
        widget=forms.TextInput(attrs={'class': 'vTextField', 'style': 'width: 100%;'})
    )
    option_3 = forms.CharField(
        label='Variant 3',
        max_length=500,
        required=True,
        widget=forms.TextInput(attrs={'class': 'vTextField', 'style': 'width: 100%;'})
    )
    option_4 = forms.CharField(
        label='Variant 4',
        max_length=500,
        required=True,
        widget=forms.TextInput(attrs={'class': 'vTextField', 'style': 'width: 100%;'})
    )
    correct_answer = forms.ChoiceField(
        label='To\'g\'ri javob',
        choices=[(0, 'Variant 1'), (1, 'Variant 2'), (2, 'Variant 3'), (3, 'Variant 4')],
        required=True,
        widget=forms.Select(attrs={'class': 'vSelectField'})
    )

    class Meta:
        model = Quiz
        fields = ['topic', 'question_text', 'option_1', 'option_2', 'option_3', 'option_4', 'correct_answer']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # If editing existing quiz, populate the option fields
        if self.instance and hasattr(self.instance, 'options') and self.instance.options:
            options = self.instance.options
            if isinstance(options, list) and len(options) >= 1:
                self.fields['option_1'].initial = options[0] if options[0] else ''
            if isinstance(options, list) and len(options) >= 2:
                self.fields['option_2'].initial = options[1] if options[1] else ''
            if isinstance(options, list) and len(options) >= 3:
                self.fields['option_3'].initial = options[2] if options[2] else ''
            if isinstance(options, list) and len(options) >= 4:
                self.fields['option_4'].initial = options[3] if options[3] else ''
            if hasattr(self.instance, 'correct_answer') and self.instance.correct_answer is not None:
                self.fields['correct_answer'].initial = self.instance.correct_answer

    def clean(self):
        cleaned_data = super().clean()
        option_1 = cleaned_data.get('option_1', '').strip()
        option_2 = cleaned_data.get('option_2', '').strip()
        option_3 = cleaned_data.get('option_3', '').strip()
        option_4 = cleaned_data.get('option_4', '').strip()

        # Check that all options are filled
        if not all([option_1, option_2, option_3, option_4]):
            raise forms.ValidationError('Barcha 4 ta variant to\'ldirilishi kerak!')

        # Check for duplicate options
        options_list = [option_1, option_2, option_3, option_4]
        if len(options_list) != len(set(options_list)):
            raise forms.ValidationError('Variantlar bir-biridan farq qilishi kerak!')

        return cleaned_data

    def save(self, commit=True):
        instance = super().save(commit=False)
        # Convert the 4 option fields to JSON array
        instance.options = [
            self.cleaned_data['option_1'].strip(),
            self.cleaned_data['option_2'].strip(),
            self.cleaned_data['option_3'].strip(),
            self.cleaned_data['option_4'].strip()
        ]
        instance.correct_answer = int(self.cleaned_data['correct_answer'])
        
        if commit:
            instance.save()
        return instance

