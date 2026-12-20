import { OrderForm } from "../components/OrderForm";

export function DepositPage() {
  return (
    <>
      <h1>Depositar</h1>
      <p className="muted">Escolha o país e o método. Um parceiro verificado entrega o USDC depois de receber o seu pagamento.</p>
      <OrderForm type="BUY_USDC" />
    </>
  );
}
