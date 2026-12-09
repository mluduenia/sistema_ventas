from django import forms

from .models import ListaPrecio


class ListaPrecioForm(forms.ModelForm):
    class Meta:
        model = ListaPrecio
        fields = ['nombre', 'descripcion', 'es_default', 'activa', 'orden']
        widgets = {
            'nombre': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Ej: Salón, Terraza, Mayorista', 'autofocus': True}),
            'descripcion': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Opcional'}),
            'es_default': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'activa': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'orden': forms.NumberInput(attrs={'class': 'form-control', 'min': 0}),
        }

    def clean_nombre(self):
        nombre = self.cleaned_data['nombre'].strip()
        qs = ListaPrecio.objects.filter(nombre__iexact=nombre).exclude(pk=self.instance.pk)
        if qs.exists():
            raise forms.ValidationError("Ya existe una lista con ese nombre.")
        return nombre

    def clean(self):
        data = super().clean()
        if data.get('es_default') and data.get('activa') is False:
            raise forms.ValidationError("La lista por defecto tiene que estar activa.")
        return data
