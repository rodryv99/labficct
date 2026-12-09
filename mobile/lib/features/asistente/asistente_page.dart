import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/network/repositorio.dart';

class _Mensaje {
  _Mensaje(this.rol, this.texto);
  final String rol; // 'usuario' | 'asistente'
  final String texto;
}

const _bienvenida =
    '¡Hola! Soy tu asistente de laboratorios. Puedo orientarte sobre cómo atender una '
    'solicitud de soporte, resolver problemas frecuentes o consultar información del sistema. '
    '¿En qué te ayudo?';

class AsistentePage extends ConsumerStatefulWidget {
  const AsistentePage({super.key});

  @override
  ConsumerState<AsistentePage> createState() => _AsistentePageState();
}

class _AsistentePageState extends ConsumerState<AsistentePage> {
  final _mensajes = <_Mensaje>[_Mensaje('asistente', _bienvenida)];
  final _controlador = TextEditingController();
  final _scroll = ScrollController();
  bool _enviando = false;

  @override
  void dispose() {
    _controlador.dispose();
    _scroll.dispose();
    super.dispose();
  }

  void _alFondo() {
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (_scroll.hasClients) {
        _scroll.animateTo(
          _scroll.position.maxScrollExtent,
          duration: const Duration(milliseconds: 250),
          curve: Curves.easeOut,
        );
      }
    });
  }

  Future<void> _enviar() async {
    final texto = _controlador.text.trim();
    if (texto.isEmpty || _enviando) return;

    // Historial previo (sin la bienvenida), antes de agregar el nuevo mensaje.
    final historial = [
      for (final m in _mensajes.skip(1)) {'rol': m.rol, 'texto': m.texto},
    ];

    setState(() {
      _mensajes.add(_Mensaje('usuario', texto));
      _enviando = true;
      _controlador.clear();
    });
    _alFondo();

    try {
      final respuesta = await ref.read(repositorioProvider).consultarAsistente(texto, historial);
      if (!mounted) return;
      setState(() {
        _mensajes.add(_Mensaje(
          'asistente',
          respuesta.isEmpty ? 'No tengo una respuesta para eso. ¿Puedes darme más detalles?' : respuesta,
        ));
        _enviando = false;
      });
    } catch (_) {
      if (!mounted) return;
      setState(() {
        _mensajes.add(_Mensaje('asistente', 'No pude responder en este momento. Inténtalo de nuevo en un rato.'));
        _enviando = false;
      });
    }
    _alFondo();
  }

  @override
  Widget build(BuildContext context) {
    final tema = Theme.of(context);
    return Scaffold(
      appBar: AppBar(title: const Text('Asistente')),
      body: Column(
        children: [
          Expanded(
            child: ListView.builder(
              controller: _scroll,
              padding: const EdgeInsets.all(12),
              itemCount: _mensajes.length + (_enviando ? 1 : 0),
              itemBuilder: (context, i) {
                if (i >= _mensajes.length) {
                  return _Burbuja(
                    esUsuario: false,
                    child: Row(
                      mainAxisSize: MainAxisSize.min,
                      children: const [
                        SizedBox(
                          height: 16,
                          width: 16,
                          child: CircularProgressIndicator(strokeWidth: 2),
                        ),
                        SizedBox(width: 8),
                        Text('Pensando…'),
                      ],
                    ),
                  );
                }
                final m = _mensajes[i];
                final esUsuario = m.rol == 'usuario';
                return _Burbuja(
                  esUsuario: esUsuario,
                  child: Text(
                    m.texto,
                    style: TextStyle(
                      color: esUsuario ? tema.colorScheme.onPrimary : tema.colorScheme.onSurface,
                    ),
                  ),
                );
              },
            ),
          ),
          SafeArea(
            top: false,
            child: Padding(
              padding: const EdgeInsets.fromLTRB(12, 6, 12, 10),
              child: Row(
                crossAxisAlignment: CrossAxisAlignment.end,
                children: [
                  Expanded(
                    child: TextField(
                      controller: _controlador,
                      minLines: 1,
                      maxLines: 5,
                      textInputAction: TextInputAction.send,
                      onSubmitted: (_) => _enviar(),
                      decoration: const InputDecoration(
                        hintText: 'Escribe tu consulta…',
                        border: OutlineInputBorder(),
                        isDense: true,
                      ),
                    ),
                  ),
                  const SizedBox(width: 8),
                  IconButton.filled(
                    onPressed: _enviando ? null : _enviar,
                    icon: const Icon(Icons.send),
                  ),
                ],
              ),
            ),
          ),
        ],
      ),
    );
  }
}

class _Burbuja extends StatelessWidget {
  const _Burbuja({required this.esUsuario, required this.child});
  final bool esUsuario;
  final Widget child;

  @override
  Widget build(BuildContext context) {
    final tema = Theme.of(context);
    return Align(
      alignment: esUsuario ? Alignment.centerRight : Alignment.centerLeft,
      child: Container(
        margin: const EdgeInsets.symmetric(vertical: 4),
        padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
        constraints: BoxConstraints(maxWidth: MediaQuery.of(context).size.width * 0.82),
        decoration: BoxDecoration(
          color: esUsuario ? tema.colorScheme.primary : tema.colorScheme.surfaceContainerHighest,
          borderRadius: BorderRadius.only(
            topLeft: const Radius.circular(16),
            topRight: const Radius.circular(16),
            bottomLeft: Radius.circular(esUsuario ? 16 : 4),
            bottomRight: Radius.circular(esUsuario ? 4 : 16),
          ),
        ),
        child: child,
      ),
    );
  }
}
