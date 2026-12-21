from django import forms

from .models import Course, CourseContent

INPUT_CLASS = ("w-full rounded-xl bg-slate-950 border border-slate-700 px-4 py-2.5 "
               "text-sm text-slate-100 placeholder-slate-500 focus:outline-none "
               "focus:border-indigo-500")


class StyledFormMixin:
    """Beri class Tailwind yang sama ke semua field."""

    def _style(self):
        for field in self.fields.values():
            if isinstance(field.widget, forms.ClearableFileInput):
                field.widget.attrs["class"] = "text-sm text-slate-300"
            else:
                field.widget.attrs["class"] = INPUT_CLASS


class CourseForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Course
        fields = ["name", "description", "price", "image", "signature"]
        widgets = {"description": forms.Textarea(attrs={"rows": 4})}

    def clean_signature(self):
        sig = self.cleaned_data.get("signature")
        if sig and hasattr(sig, "size") and sig.size > 1024 * 1024:
            raise forms.ValidationError("Ukuran file tanda tangan maksimal 1 MB.")
        return sig

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._style()


class ContentForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = CourseContent
        fields = ["name", "description", "video_url", "file_attachment", "parent_id"]
        widgets = {"description": forms.Textarea(attrs={"rows": 3})}

    def __init__(self, *args, course=None, **kwargs):
        super().__init__(*args, **kwargs)
        # Induk hanya boleh berasal dari konten di kursus yang sama.
        self.fields["parent_id"].queryset = (
            CourseContent.objects.filter(course_id=course) if course else CourseContent.objects.none()
        )
        self.fields["parent_id"].empty_label = "- (tanpa induk / bab utama) -"
        self._style()
