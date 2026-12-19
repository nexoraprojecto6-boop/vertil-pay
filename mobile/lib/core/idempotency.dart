import 'package:uuid/uuid.dart';

const _uuid = Uuid();
String newIdempotencyKey() => _uuid.v4();
