from django.urls import path

from .views import ConsultarAsistenteView, EstadoAsistenteView

urlpatterns = [
    path("asistente/estado/", EstadoAsistenteView.as_view(), name="asistente-estado"),
    path("asistente/consultar/", ConsultarAsistenteView.as_view(), name="asistente-consultar"),
]
