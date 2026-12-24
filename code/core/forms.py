import re

from django import forms
from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError

from .models import Course, CourseContent

USERNAME_RE = re.compile(r"^[A-Za-z0-9_.@+-]{5,150}$")
PASSWORD_RE = re.compile(r"^(?=.*[A-Za-z])(?=.*\d).+$")

INPUT_CLASS = ("w-full rounded-xl bg-slate-950/90 border border-slate-700/90 px-4 py-2.5 "
               "text-sm text-slate-100 placeholder-slate-500 transition-colors "
               "focus:outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-500/20")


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


class RegisterForm(StyledFormMixin, forms.Form):
    """Form pendaftaran akun siswa lewat web (selaras dengan aturan API v4)."""
    username = forms.CharField(
        label="Username",
        max_length=150,
        widget=forms.TextInput(attrs={"placeholder": "contoh: budi_santoso", "autocomplete": "username", "autofocus": True}),
    )
    first_name = forms.CharField(
        label="Nama depan",
        max_length=150,
        required=False,
        widget=forms.TextInput(attrs={"placeholder": "Budi", "autocomplete": "given-name"}),
    )
    last_name = forms.CharField(
        label="Nama belakang",
        max_length=150,
        required=False,
        widget=forms.TextInput(attrs={"placeholder": "Santoso", "autocomplete": "family-name"}),
    )
    email = forms.EmailField(
        label="Email",
        widget=forms.EmailInput(attrs={"placeholder": "nama@email.com", "autocomplete": "email"}),
    )
    password = forms.CharField(
        label="Password",
        widget=forms.PasswordInput(attrs={"placeholder": "Minimal 8 karakter, huruf & angka", "autocomplete": "new-password"}),
    )
    password_confirm = forms.CharField(
        label="Ulangi password",
        widget=forms.PasswordInput(attrs={"placeholder": "Ketik ulang password", "autocomplete": "new-password"}),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._style()

    def clean_username(self):
        username = self.cleaned_data["username"].strip()
        if not USERNAME_RE.match(username):
            raise forms.ValidationError("Username 5–150 karakter: huruf, angka, dan . _ @ + -")
        if User.objects.filter(username__iexact=username).exists():
            raise forms.ValidationError("Username sudah dipakai, coba yang lain.")
        return username

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("Email sudah terdaftar.")
        return email

    def clean_password(self):
        password = self.cleaned_data["password"]
        if len(password) < 8:
            raise forms.ValidationError("Password minimal terdiri dari 8 karakter.")
        if not PASSWORD_RE.match(password):
            raise forms.ValidationError("Password harus mengandung huruf dan angka.")
        return password

    def clean(self):
        cleaned = super().clean()
        password = cleaned.get("password")
        confirm = cleaned.get("password_confirm")
        if password and confirm and password != confirm:
            self.add_error("password_confirm", "Konfirmasi password tidak cocok.")
        elif password:
            candidate = User(
                username=cleaned.get("username", ""),
                email=cleaned.get("email", ""),
                first_name=cleaned.get("first_name", ""),
                last_name=cleaned.get("last_name", ""),
            )
            try:
                validate_password(password, user=candidate)
            except DjangoValidationError as exc:
                self.add_error("password", " ".join(exc.messages))
        return cleaned

    def save(self):
        return User.objects.create_user(
            username=self.cleaned_data["username"],
            email=self.cleaned_data["email"],
            password=self.cleaned_data["password"],
            first_name=self.cleaned_data.get("first_name", "").strip(),
            last_name=self.cleaned_data.get("last_name", "").strip(),
        )
