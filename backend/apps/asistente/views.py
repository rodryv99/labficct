from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.errores import ErrorNegocio
from apps.core.roles import Rol

from . import services
from .serializers import ConsultaAsistenteSerializer, RespuestaAsistenteSerializer

# Quiénes pueden usar el asistente: el auxiliar (destinatario del RF15) y la
# administración, que también opera los laboratorios.
ROLES_PERMITIDOS = {Rol.AUXILIAR, Rol.ADMIN, Rol.SUPERADMIN}


class ConsultarAsistenteView(APIView):
    """RF15 — Consultar asistente virtual (chatbot)."""

    permission_classes = [IsAuthenticated]

    @extend_schema(request=ConsultaAsistenteSerializer, responses=RespuestaAsistenteSerializer)
    def post(self, request):
        if request.user.rol not in ROLES_PERMITIDOS:
            raise ErrorNegocio(
                "El asistente está disponible para los auxiliares.",
                codigo="rol_no_permitido",
                status_code=status.HTTP_403_FORBIDDEN,
            )
        entrada = ConsultaAsistenteSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        texto = services.responder(
            request.user,
            entrada.validated_data["mensaje"],
            entrada.validated_data.get("historial", []),
        )
        return Response({"respuesta": texto})


class EstadoAsistenteView(APIView):
    """Indica si el asistente está configurado y disponible."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(
            {
                "disponible": services.asistente_disponible(),
                "permitido": request.user.rol in ROLES_PERMITIDOS,
            }
        )
