from django import forms 
from .models import Document

class DocumentForm(forms.ModelForm):
    class Meta:
        model = Document
        fields = ['title', 'file']

        widgets = {
            'title': forms.TextInput(attrs={'placeholder': 'np. Umowa'}),
        }

    # Django po wywołaniu form.is_valid() szuka funkcji w formularzu o nazwie clean_<nazwa_pola> i je wywołuje
    def clean_file(self):
        f = self.cleaned_data['file']
        if not f.name.lower().endswith('.pdf'):
            raise forms.ValidationError("Dozwolone są tylko pliki PDF.")
        if f.size > 10*1024*1024: #10MB
            raise forms.ValidationError("Plik jest za duy (limit 10MB)")
        return f
    
class DocumentTitleForm(forms.ModelForm):
    class Meta:
        model = Document
        fields = ['title']

        widgets = {
            'title': forms.TextInput(attrs={'placeholder': 'Nowy tytuł pdf'}),
        }

    # Django po wywołaniu form.is_valid() szuka funkcji w formularzu o nazwie clean_<nazwa_pola> i je wywołuje
    def clean_title(self):
        title = self.cleaned_data['title']
        if len(title) > 60:
            raise forms.ValidationError("Tytuł moze mieć maks. 60 znaków")
        return title