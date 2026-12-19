import 'package:flutter_test/flutter_test.dart';
import 'package:vertil_pay/core/money.dart';

void main() {
  test('formatMoney agrupa milhares e usa 2 casas', () {
    expect(formatMoney('1234567.8900', 'AOA'), '1 234 567,89 AOA');
    expect(formatMoney('0', 'USD'), '0,00 USD');
    expect(formatMoney('-50.5', 'AOA'), '-50,50 AOA');
  });

  test('parseAmount valida entrada monetária sem usar double', () {
    expect(parseAmount('100'), '100');
    expect(parseAmount('10,5'), '10.5');
    expect(parseAmount('0'), isNull);
    expect(parseAmount('0.00'), isNull);
    expect(parseAmount('-5'), isNull);
    expect(parseAmount('1.234'), isNull);
    expect(parseAmount('abc'), isNull);
  });
}
