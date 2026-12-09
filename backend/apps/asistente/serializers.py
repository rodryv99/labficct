from rest_framework import serializers


class MensajeHistorialSerializer(serializers.Serializer):
    rol = serializers.ChoiceField(choices=["usuario", "asistente"])
    texto = serializers.CharField(allow_blank=True, trim_whitespace=False)


class ConsultaAsistenteSerializer(serializers.Serializer):
    mensaje = serializers.CharField(max_length=2000)
    historial = MensajeHistorialSerializer(many=True, required=False, default=list)


class RespuestaAsistenteSerializer(serializers.Serializer):
    respuesta = serializers.CharField()
