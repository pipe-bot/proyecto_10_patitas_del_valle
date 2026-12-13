from django.contrib import admin
from django import forms

from .models import Cita


class CitaAdminForm(forms.ModelForm):
    class Meta:
        model = Cita
        fields = '__all__'

    def clean_estado(self):
        nuevo = self.cleaned_data['estado']
        anterior = Cita.objects.select_for_update().filter(pk=self.instance.pk).values_list('estado', flat=True).first()
        if anterior in ('CANCELADA', 'REALIZADA') and nuevo != anterior:
            raise forms.ValidationError('Una cita finalizada no se puede reabrir.')
        return nuevo


class CitaAdmin(admin.ModelAdmin):
    form = CitaAdminForm
    readonly_fields = ('servicio', 'mascota', 'cliente', 'fecha_hora', 'observaciones')

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    list_display = ("servicio", "mascota", "cliente", "fecha_hora", "estado")
    list_filter = ("estado", "servicio__tipo")
    search_fields = ("mascota__nombre", "cliente__username")



admin.site.register(Cita, CitaAdmin)
