"""上传表单与输入校验。"""
from django import forms


class ImageUploadForm(forms.Form):
    image = forms.ImageField(label="待检测图片")

    def clean_image(self):
        image = self.cleaned_data["image"]
        if image.size > 10 * 1024 * 1024:
            raise forms.ValidationError("图片不能超过 10 MB。")
        if image.content_type not in {"image/jpeg", "image/png", "image/webp"}:
            raise forms.ValidationError("仅支持 JPEG、PNG、WebP 图片。")
        return image
