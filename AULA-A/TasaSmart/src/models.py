from dataclasses import dataclass
from abc import ABC, abstractmethod

@dataclass
class MarketRates:
    fecha: object
    tasa_bcv: float
    banco_compra: float
    banco_venta: float
    p2p_compra: float
    p2p_venta: float

    def spread_p2p(self) -> float:
        return ((self.p2p_compra - self.p2p_venta) / self.p2p_venta) * 100

    def brecha_p2p_vs_bcv(self) -> float:
        return ((self.p2p_compra - self.tasa_bcv) / self.tasa_bcv) * 100

@dataclass
class PaymentScenario:
    descripcion: str
    monto_factura: float
    moneda_factura: str # "VES" o "USD"
    acepta_usdt: bool
    tasa_comercio: float # Tasa a la que el comercio cobra el dolar (Por ejemplo bcv)

@dataclass
class PaymentResult:
    ruta_nombre: str
    moneda_usada: str
    monto_desembolsado_origen: float
    costo_equivalente_bs: float
    costo_equivalente_usdt: float
    viable: bool
    motivo_no_viable: str = ""

# Clase base de rutas
class PaymentRoute(ABC):
    nombre = "Ruta base"

    def __init__(self, comision_pct=0, comision_fija=0):
        self.comision_pct = comision_pct
        self.comision_fija = comision_fija

    def _costo_con_comision(self, monto_neto: float) -> float:
        """Calcula el monto bruto necesario para cubrir el neto tras la comision."""
        if not 0 <= self.comision_pct < 100:
            raise ValueError("comision porcentual invalida")
        return (monto_neto + self.comision_fija) / (1 - self.comision_pct / 100)

    @abstractmethod
    def calcular_costo(self, escenario: PaymentScenario, rates: MarketRates) -> PaymentResult:
        pass

# Subclases (rutas de pago)

class PagoDirectoBs(PaymentRoute):
    """El usuario tiene bolivares y paga en Bs. Si la factura es USD, usa la tasa del comercio."""
    nombre = "Pago Directo en Bolivares"

    def calcular_costo(self, escenario: PaymentScenario, rates: MarketRates) -> PaymentResult:
        if escenario.moneda_factura == "USD":
            monto_bs_neto = escenario.monto_factura * escenario.tasa_comercio
        else:
            monto_bs_neto = escenario.monto_factura

        monto_bs_bruto = self._costo_con_comision(monto_bs_neto)

        return PaymentResult(
            ruta_nombre=self.nombre,
            moneda_usada="VES",
            monto_desembolsado_origen=monto_bs_bruto,
            costo_equivalente_bs=monto_bs_bruto,
            costo_equivalente_usdt=monto_bs_bruto / rates.tasa_bcv, 
            viable=True
        )

class PagoDirectoUSDT(PaymentRoute):
    """El usuario tiene USDT y el comercio acepta USDT directamente."""
    nombre = "Pago Directo en USDT"

    def calcular_costo(self, escenario: PaymentScenario, rates: MarketRates) -> PaymentResult:
        if not escenario.acepta_usdt:
            return PaymentResult(self.nombre, "USDT", 0, 0, 0, False, "El comercio no acepta USDT")

        if escenario.moneda_factura == "VES":
            monto_usdt_neto = escenario.monto_factura / escenario.tasa_comercio

        else:
            monto_usdt_neto = escenario.monto_factura

        monto_usdt_bruto = self._costo_con_comision(monto_usdt_neto)

        return PaymentResult(
            ruta_nombre=self.nombre,
            moneda_usada="USDT",
            monto_desembolsado_origen=monto_usdt_bruto,
            costo_equivalente_bs=monto_usdt_bruto * rates.p2p_venta, # Costo de oportunidad en bs
            costo_equivalente_usdt=monto_usdt_bruto,
            viable=True
        )
    
class VenderUSDT_PagarBs(PaymentRoute):
    """El usuario tiene USDT, los vende en p2p (p2p_venta) para obtener Bs y paga."""
    nombre = "Vender USDT en p2p y Pagar en Bs"

    def calcular_costo(self, escenario: PaymentScenario, rates: MarketRates) -> PaymentResult:
        if escenario.moneda_factura == "USD":
            monto_bs_neto = escenario.monto_factura * escenario.tasa_comercio

        else:
            monto_bs_neto = escenario.monto_factura

        # Monto en Bs que necesito cubrir (Incluye la comision bancaria)
        monto_bs_bruto = self._costo_con_comision(monto_bs_neto)

        # Cuantos USDT debo vender a la tasa p2p_venta para obtener esos bolivares
        monto_usdt_necesario = monto_bs_bruto / rates.p2p_venta

        return PaymentResult(
            ruta_nombre=self.nombre, 
            moneda_usada="USDT", 
            monto_desembolsado_origen=monto_usdt_necesario, 
            costo_equivalente_bs=monto_bs_bruto, 
            costo_equivalente_usdt=monto_usdt_necesario, 
            viable=True
        )

class ComprarUSDT_PagarUSDT(PaymentRoute):
    """El usuario tiene bolivares, compra USDT en p2p (p2p_compra) y paga en USDT."""
    nombre = "Comprar USDT en p2p y Pagar en USDT"

    def calcular_costo(self, escenario: PaymentScenario, rates: MarketRates) -> PaymentResult:
        if not escenario.acepta_usdt:
            return PaymentResult(self.nombre, "VES", 0, 0, 0, False, "El comercio no acepta USDT")

        if escenario.moneda_factura == "VES":
            monto_usdt_neto = escenario.monto_factura / escenario.tasa_comercio

        else:
            monto_usdt_neto = escenario.monto_factura

        monto_usdt_bruto = self._costo_con_comision(monto_usdt_neto)

        # Costo en bolivares de comprar esos USDT
        monto_bs_necesario = monto_usdt_bruto * rates.p2p_compra

        return PaymentResult(
            ruta_nombre=self.nombre,
            moneda_usada="VES",
            monto_desembolsado_origen=monto_bs_necesario,
            costo_equivalente_bs=monto_bs_necesario,
            costo_equivalente_usdt=monto_usdt_bruto,
            viable=True
        )

class UsarDivisasBanco(PaymentRoute):
    """El usuario tiene divisas en el banco (banco_venta) y paga con ellas."""
    nombre = "Usar Divisas Bancarias"

    def calcular_costo(self, escenario: PaymentScenario, rates: MarketRates) -> PaymentResult:
        if escenario.moneda_factura == "VES":
            monto_usd_neto = escenario.monto_factura / escenario.tasa_comercio

        else:
            monto_usd_neto = escenario.monto_factura

        monto_usd_bruto = self._costo_con_comision(monto_usd_neto)

        # Costo en bolivares de adquirir esos dolares
        monto_bs_necesario = monto_usd_bruto * rates.banco_venta

        return PaymentResult(
            ruta_nombre=self.nombre,
            moneda_usada="USD",
            monto_desembolsado_origen=monto_usd_bruto,
            costo_equivalente_bs=monto_bs_necesario,
            costo_equivalente_usdt=monto_bs_necesario / rates.p2p_venta,
            viable=True
        )
