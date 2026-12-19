import 'package:flutter/material.dart';
import 'package:image_picker/image_picker.dart';
import 'package:provider/provider.dart';

import '../core/api_client.dart';
import '../core/labels.dart';
import '../core/models.dart';
import '../core/money.dart';
import '../state/auth_state.dart';
import '../widgets/common.dart';

const int _maxBytes = 5 * 1024 * 1024;

class IdentityScreen extends StatefulWidget {
  const IdentityScreen({super.key});
  @override
  State<IdentityScreen> createState() => _IdentityScreenState();
}

class _IdentityScreenState extends State<IdentityScreen> {
  late Future<IdentityInfo?> _future;
  final _picker = ImagePicker();
  bool _accepted = false, _busy = false;
  String _docType = 'ANGOLA_BI';
  String? _error, _info;

  @override
  void initState() {
    super.initState();
    _future = context.read<AuthState>().api.identityStatus();
  }

  void _reload() => setState(() => _future = context.read<AuthState>().api.identityStatus());

  Future<void> _run(Future<void> Function() fn, {String? ok}) async {
    setState(() {
      _busy = true;
      _error = null;
      _info = null;
    });
    try {
      await fn();
      if (ok != null) _info = ok;
      _reload();
      if (mounted) await context.read<AuthState>().reloadUser();
    } catch (e) {
      _error = errorText(e);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _pick(String kind) async {
    ImageSource? source = ImageSource.camera;
    if (kind != 'SELFIE') {
      source = await showModalBottomSheet<ImageSource>(
        context: context,
        builder: (ctx) => SafeArea(
          child: Column(mainAxisSize: MainAxisSize.min, children: [
            ListTile(leading: const Icon(Icons.photo_camera), title: const Text('Tirar fotografia'), onTap: () => Navigator.pop(ctx, ImageSource.camera)),
            ListTile(leading: const Icon(Icons.photo_library), title: const Text('Escolher da galeria'), onTap: () => Navigator.pop(ctx, ImageSource.gallery)),
          ]),
        ),
      );
    }
    if (source == null) return;
    final XFile? file = await _picker.pickImage(
      source: source,
      imageQuality: 90,
      maxWidth: 2400,
      preferredCameraDevice: kind == 'SELFIE' ? CameraDevice.front : CameraDevice.rear,
    );
    if (file == null) return;
    if (await file.length() > _maxBytes) {
      setState(() => _error = 'Ficheiro acima de 5 MB.');
      return;
    }
    await _run(() => context.read<AuthState>().api.identityUpload(kind, _docType, file.path), ok: 'Ficheiro enviado.');
  }

  @override
  Widget build(BuildContext context) => Scaffold(
        appBar: AppBar(title: const Text('Verificação de identidade')),
        body: ListView(padding: const EdgeInsets.all(16), children: [
          if (_error != null) Banner2(_error!, kind: BannerKind.error),
          if (_info != null) Banner2(_info!, kind: BannerKind.success),
          AsyncBody<IdentityInfo?>(future: _future, onRetry: _reload, builder: _body),
        ]),
      );

  Widget _body(IdentityInfo? v) {
    final api = context.read<AuthState>().api;
    if (v == null) {
      return SectionCard(
        title: 'Consentimento',
        child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          const Text('Vamos recolher imagens do seu documento e do seu rosto (dados biométricos). São guardadas cifradas, acedidas apenas por revisores autorizados (com registo de auditoria) e eliminadas após o prazo de retenção.'),
          CheckboxListTile(
            contentPadding: EdgeInsets.zero,
            value: _accepted,
            onChanged: (x) => setState(() => _accepted = x ?? false),
            title: const Text('Autorizo o tratamento dos meus dados biométricos para verificação de identidade.'),
            controlAffinity: ListTileControlAffinity.leading,
          ),
          BusyButton(text: 'Continuar', busy: _busy, onPressed: _accepted ? () => _run(api.identityConsent) : null),
        ]),
      );
    }
    final open = v.status == 'NOT_STARTED' || v.status == 'PENDING';
    if (!open) {
      return SectionCard(
        title: 'Estado',
        child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          Align(alignment: Alignment.centerLeft, child: StatusChip(v.status)),
          gap(),
          if (v.status == 'VERIFIED') Banner2('Identidade verificada (válida até ${formatDate(v.validUntil)}).', kind: BannerKind.success),
          if (v.status == 'NEEDS_REVIEW') const Banner2('Os seus documentos estão em revisão manual. Será informado após a decisão.'),
          if (v.status == 'PROCESSING') const Banner2('A processar…'),
          if (v.status == 'REJECTED' || v.status == 'EXPIRED') ...[
            Banner2('${label(v.status)}${v.reason != null ? ': ${v.reason}' : ''}', kind: BannerKind.error),
            BusyButton(text: 'Recomeçar verificação', busy: _busy, onPressed: () => _run(api.identityConsent)),
          ],
        ]),
      );
    }
    Widget item(String kind, String text, bool required) => ListTile(
          contentPadding: EdgeInsets.zero,
          leading: Icon(v.uploaded.contains(kind) ? Icons.check_circle : Icons.upload_file, color: v.uploaded.contains(kind) ? Colors.green : null),
          title: Text('$text${required ? ' *' : ''}'),
          subtitle: Text(v.uploaded.contains(kind) ? 'Enviado — toque para substituir' : 'JPEG/PNG, máx. 5 MB'),
          onTap: _busy ? null : () => _pick(kind),
        );
    return SectionCard(
      title: 'Enviar documentos',
      child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        DropdownButtonFormField<String>(
          value: _docType,
          decoration: const InputDecoration(labelText: 'Tipo de documento'),
          items: const [
            DropdownMenuItem(value: 'ANGOLA_BI', child: Text('Bilhete de Identidade (Angola)')),
            DropdownMenuItem(value: 'PASSPORT', child: Text('Passaporte')),
            DropdownMenuItem(value: 'OTHER', child: Text('Outro')),
          ],
          onChanged: (x) => setState(() => _docType = x ?? 'ANGOLA_BI'),
        ),
        item('DOCUMENT_FRONT', 'Documento — frente', true),
        item('DOCUMENT_BACK', 'Documento — verso', false),
        item('SELFIE', 'Selfie (câmara frontal, boa iluminação)', true),
        gap(),
        BusyButton(
          text: 'Submeter para verificação',
          busy: _busy,
          onPressed: (v.uploaded.contains('DOCUMENT_FRONT') && v.uploaded.contains('SELFIE')) ? () => _run(api.identitySubmit) : null,
        ),
      ]),
    );
  }
}
