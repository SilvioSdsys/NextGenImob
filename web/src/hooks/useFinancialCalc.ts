import { useMemo } from "react";
import type { BalloonItem } from "@/types/proposal";

interface CalcInputs {
  unitPrice: number;
  entryPercent: number;
  monthlyInstallments: number;
  balloonSchedule: BalloonItem[];
  keysValue: number;
  discountPercent: number;
}

interface CalcResult {
  entryValue: number;
  discountValue: number;
  finalPrice: number;
  monthlyValue: number;
  balloonTotal: number;
  totalComputed: number;
  isConsistent: boolean;
  consistencyDiff: number;
}

export function useFinancialCalc(inputs: CalcInputs): CalcResult {
  return useMemo(() => {
    const {
      unitPrice,
      entryPercent,
      monthlyInstallments,
      balloonSchedule,
      keysValue,
      discountPercent,
    } = inputs;

    const discountValue = (unitPrice * discountPercent) / 100;
    const finalPrice = unitPrice - discountValue;
    const entryValue = (finalPrice * entryPercent) / 100;
    const balloonTotal = balloonSchedule.reduce((sum, b) => sum + b.value, 0);

    const remainingAfterEntry =
      finalPrice - entryValue - balloonTotal - keysValue;
    const monthlyValue =
      monthlyInstallments > 0 ? remainingAfterEntry / monthlyInstallments : 0;

    const totalComputed =
      entryValue +
      monthlyValue * monthlyInstallments +
      balloonTotal +
      keysValue;

    const consistencyDiff = Math.abs(totalComputed - finalPrice);
    const isConsistent = consistencyDiff <= 1.0;

    return {
      entryValue: Math.round(entryValue * 100) / 100,
      discountValue: Math.round(discountValue * 100) / 100,
      finalPrice: Math.round(finalPrice * 100) / 100,
      monthlyValue: Math.round(monthlyValue * 100) / 100,
      balloonTotal: Math.round(balloonTotal * 100) / 100,
      totalComputed: Math.round(totalComputed * 100) / 100,
      isConsistent,
      consistencyDiff,
    };
  }, [
    inputs.unitPrice,
    inputs.entryPercent,
    inputs.monthlyInstallments,
    inputs.balloonSchedule,
    inputs.keysValue,
    inputs.discountPercent,
  ]);
}
