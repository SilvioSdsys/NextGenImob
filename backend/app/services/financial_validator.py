"""
Validação financeira de propostas. O backend é a lei; o frontend valida apenas para UX.
Qualquer bypass no frontend é capturado aqui com HTTP 422.
"""
from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Optional

from app.models.development import Development
from app.models.unit import Unit


@dataclass
class FinancialValidationResult:
    is_valid: bool
    requires_approval: bool  # True se desconto acima do limite do corretor
    requires_admin: bool  # True se desconto acima do limite do gerente
    errors: list[dict]  # Lista de erros de validação (422 se não vazio)
    total_computed: Decimal  # Valor total calculado para verificação de consistência


def validate_proposal(
    unit: Unit,
    development: Development,
    entry_value: Decimal,
    entry_percent: Decimal,
    monthly_installments: int,
    monthly_value: Decimal,
    balloon_schedule: list[Any],  # [{"date": "...", "value": ...}]
    keys_value: Optional[Decimal],
    total_value: Decimal,
    discount_percent: Decimal,
    *,
    enforce_minimum_entry: bool = True,
) -> FinancialValidationResult:
    """
    Executa todas as validações financeiras (Vol. 3, Seção 4.2).

    Retorna FinancialValidationResult.
    Se errors não vazio: o endpoint deve retornar HTTP 422 com a lista de erros.
    Se requires_approval=True: proposta criada com status=pending_approval.
    """
    errors: list[dict] = []
    requires_approval = False
    requires_admin = False

    # 1. Valores negativos ou zero
    for field_name, value in [
        ("entry_value", entry_value),
        ("monthly_value", monthly_value),
        ("total_value", total_value),
    ]:
        if value <= 0:
            errors.append({"error": "invalid_values", "field": field_name})

    if monthly_installments <= 0:
        errors.append({"error": "invalid_values", "field": "monthly_installments"})

    # 2. Entrada mínima (corretor: obrigatória; gerente/admin: validação relaxada no endpoint)
    min_entry = development.min_entry_percent
    if enforce_minimum_entry and entry_percent < min_entry:
        # A "entrada" é calculada sobre o preço final (já considerando desconto).
        final_price = unit.current_price - (unit.current_price * discount_percent / 100)
        min_value = final_price * min_entry / 100
        errors.append(
            {
                "error": "entry_below_minimum",
                "min_percent": float(min_entry),
                "received_percent": float(entry_percent),
                "min_value": float(min_value),
                "provided_percent": float(entry_percent),  # compatibilidade
                "message": f"Entrada mínima é {float(min_entry)}%",
            }
        )

    # 3. Total mínimo: não pode ser abaixo do valor que o desconto implica.
    # Se desconto dentro do limite: piso = preço - max_discount (política).
    # Se desconto acima do limite: piso = preço - (preço * discount_percent/100) para permitir pending_approval.
    if discount_percent <= development.max_discount_percent:
        max_discount_absolute = unit.current_price * development.max_discount_percent / 100
        min_total_allowed = unit.current_price - max_discount_absolute
    else:
        min_total_allowed = unit.current_price - (unit.current_price * discount_percent / 100)
    if total_value < min_total_allowed:
        errors.append({
            "error": "total_below_minimum",
            "min_total": float(min_total_allowed),
            "provided_total": float(total_value),
        })

    # 4. Consistência matemática (tolerância de R$ 1,00 por arredondamento)
    balloon_total = sum(
        Decimal(str(b.get("value", 0))) for b in (balloon_schedule or [])
    )
    keys = keys_value or Decimal("0")
    computed = (
        entry_value
        + (monthly_value * monthly_installments)
        + balloon_total
        + keys
    ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    total_rounded = total_value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    if abs(computed - total_rounded) > Decimal("1.00"):
        errors.append({
            "error": "values_inconsistent",
            "expected": float(total_rounded),
            "computed": float(computed),
            "difference": float(abs(computed - total_rounded)),
        })

    # 5. Desconto acima do limite → pending_approval (NÃO é erro)
    max_discount = development.max_discount_percent
    if discount_percent > max_discount:
        requires_approval = True
        if discount_percent > max_discount * Decimal("1.5"):
            requires_admin = True

    return FinancialValidationResult(
        is_valid=len(errors) == 0,
        requires_approval=requires_approval,
        requires_admin=requires_admin,
        errors=errors,
        total_computed=computed,
    )
