class AppUser {
  final String id, email, fullName, country, status, identityStatus, role;
  final String? phone;
  final bool mfaEnabled;
  AppUser.fromJson(Map<String, dynamic> j)
      : id = j['id'] as String,
        email = j['email'] as String,
        fullName = j['full_name'] as String,
        country = j['country'] as String,
        status = j['status'] as String,
        identityStatus = j['identity_status'] as String,
        role = (j['role'] ?? 'USER') as String,
        phone = j['phone'] as String?,
        mfaEnabled = j['mfa_enabled'] as bool;
  bool get identityVerified => identityStatus == 'VERIFIED';
}

class Wallet {
  final String id, currency, status, available, reserved;
  Wallet.fromJson(Map<String, dynamic> j)
      : id = j['id'] as String,
        currency = j['currency'] as String,
        status = j['status'] as String,
        available = j['available_balance'].toString(),
        reserved = j['reserved_balance'].toString();
}

class Deposit {
  final String id, amount, currency, status, reference, expiresAt;
  final bool simulated;
  Deposit.fromJson(Map<String, dynamic> j)
      : id = j['id'] as String,
        amount = j['amount'].toString(),
        currency = j['currency'] as String,
        status = j['status'] as String,
        reference = j['reference'] as String,
        expiresAt = j['expires_at'] as String,
        simulated = ((j['instructions'] as Map?)?['simulated']) == true;
}

class Withdrawal {
  final String id, amount, currency, status, reference, destinationMasked, createdAt;
  final String? rejectionReason, contestedAt;
  Withdrawal.fromJson(Map<String, dynamic> j)
      : id = j['id'] as String,
        amount = j['amount'].toString(),
        currency = j['currency'] as String,
        status = j['status'] as String,
        reference = j['reference'] as String,
        destinationMasked = j['destination_masked'] as String,
        createdAt = j['created_at'] as String,
        rejectionReason = j['rejection_reason'] as String?,
        contestedAt = j['contested_at'] as String?;
}

class Payment {
  final String id, amount, currency, status, reference;
  Payment.fromJson(Map<String, dynamic> j)
      : id = j['id'] as String,
        amount = j['amount'].toString(),
        currency = j['currency'] as String,
        status = j['status'] as String,
        reference = j['reference'] as String;
}

class Txn {
  final String id, type, amount, currency, status, reference, createdAt;
  final String? description;
  Txn.fromJson(Map<String, dynamic> j)
      : id = j['id'] as String,
        type = j['type'] as String,
        amount = j['amount'].toString(),
        currency = j['currency'] as String,
        status = j['status'] as String,
        reference = j['reference'] as String,
        createdAt = j['created_at'] as String,
        description = j['description'] as String?;
}

class PageResult<T> {
  final List<T> items;
  final int total, page, pages;
  PageResult(this.items, this.total, this.page, this.pages);
  factory PageResult.fromJson(Map<String, dynamic> j, T Function(Map<String, dynamic>) f) => PageResult(
        (j['items'] as List).map((e) => f(e as Map<String, dynamic>)).toList(),
        j['total'] as int,
        j['page'] as int,
        j['pages'] as int,
      );
}

class IdentityInfo {
  final String status;
  final String? reason, validUntil;
  final List<String> uploaded;
  IdentityInfo.fromJson(Map<String, dynamic> j)
      : status = j['status'] as String,
        reason = j['reason'] as String?,
        validUntil = j['valid_until'] as String?,
        uploaded = ((j['uploaded'] ?? []) as List).map((e) => e.toString()).toList();
}

class SessionInfo {
  final String id, lastSeenAt;
  final String? ip, userAgent;
  final bool current;
  SessionInfo.fromJson(Map<String, dynamic> j)
      : id = j['id'] as String,
        lastSeenAt = j['last_seen_at'] as String,
        ip = j['ip_address'] as String?,
        userAgent = j['user_agent'] as String?,
        current = j['current'] == true;
}
