from django import forms

from apps.configuracion.models import Sucursal

from .models import Mesa, Salon, Zona


class SalonForm(forms.ModelForm):
    class Meta:
        model = Salon
        fields = ['sucursal', 'nombre', 'orden', 'activo']
        widgets = {
            'sucursal': forms.Select(attrs={'class': 'form-select'}),
            'nombre': forms.TextInput(attrs={'class': 'form-control', 'autofocus': True}),
            'orden': forms.NumberInput(attrs={'class': 'form-control', 'min': 0}),
            'activo': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }

    def __init__(self, *args, sucursal_inicial=None, **kwargs):
        super().__init__(*args, **kwargs)
        f = self.fields['sucursal']
        f.required = True
        f.empty_label = "— Elegí la sucursal —"
        # activas, más la que ya tenga el salón (por si se desactivó después)
        ids = [self.instance.sucursal_id] if self.instance.sucursal_id else []
        f.queryset = Sucursal.objects.filter(activa=True) | Sucursal.objects.filter(pk__in=ids)
        if not self.instance.pk:
            if sucursal_inicial:
                f.initial = sucursal_inicial
            elif f.queryset.count() == 1:
                f.initial = f.queryset.first().pk

    def clean(self):
        data = super().clean()
        nombre = (data.get('nombre') or '').strip()
        suc = data.get('sucursal')
        if nombre and suc:
            qs = Salon.objects.filter(sucursal=suc, nombre__iexact=nombre).exclude(pk=self.instance.pk)
            if qs.exists():
                self.add_error('nombre', "Ya existe un salón con ese nombre en esa sucursal.")
            data['nombre'] = nombre
        return data


class ZonaForm(forms.ModelForm):
    class Meta:
        model = Zona
        fields = ['nombre', 'orden', 'activa']
        widgets = {
            'nombre': forms.TextInput(attrs={'class': 'form-control', 'autofocus': True}),
            'orden': forms.NumberInput(attrs={'class': 'form-control', 'min': 0}),
            'activa': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }

    def __init__(self, *args, salon=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.salon = salon or self.instance.salon

    def clean_nombre(self):
        nombre = self.cleaned_data['nombre'].strip()
        qs = Zona.objects.filter(salon=self.salon, nombre__iexact=nombre).exclude(pk=self.instance.pk)
        if qs.exists():
            raise forms.ValidationError("Ya existe una zona con ese nombre en este salón.")
        return nombre


class MesaForm(forms.ModelForm):
    class Meta:
        model = Mesa
        fields = ['zona', 'nombre', 'capacidad', 'forma', 'orden', 'activa']
        widgets = {
            'zona': forms.Select(attrs={'class': 'form-select'}),
            'nombre': forms.TextInput(attrs={'class': 'form-control', 'autofocus': True}),
            'capacidad': forms.NumberInput(attrs={'class': 'form-control', 'min': 1}),
            'forma': forms.Select(attrs={'class': 'form-select'}),
            'orden': forms.NumberInput(attrs={'class': 'form-control', 'min': 0}),
            'activa': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }

    def __init__(self, *args, salon=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.salon = salon or self.instance.zona.salon
        # Solo se puede mover la mesa entre zonas del mismo salón
        self.fields['zona'].queryset = Zona.objects.filter(salon=self.salon)
        self.fields['zona'].empty_label = None
        self.fields['forma'].required = False

    def clean_forma(self):
        return self.cleaned_data.get('forma') or self.instance.forma or 'CUADRADA'

    def clean_capacidad(self):
        cap = self.cleaned_data['capacidad']
        if cap < 1:
            raise forms.ValidationError("La capacidad tiene que ser al menos 1.")
        return cap

    def clean_nombre(self):
        nombre = self.cleaned_data['nombre'].strip()
        qs = Mesa.objects.filter(zona__salon=self.salon, nombre__iexact=nombre).exclude(pk=self.instance.pk)
        if qs.exists():
            raise forms.ValidationError("Ya existe una mesa con ese nombre en este salón.")
        return nombre
