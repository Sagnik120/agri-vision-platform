"use client";

import { useQuery } from "@tanstack/react-query";

import { farmCycleApi } from "@/core/api/farm-cycle";

export const useCatalog = () => useQuery({ queryKey: ["catalog"], queryFn: farmCycleApi.catalog, staleTime: Infinity });
export const usePlans = () => useQuery({ queryKey: ["plans"], queryFn: farmCycleApi.plans });
export const useHerd = () => useQuery({ queryKey: ["herd"], queryFn: farmCycleApi.herd });
export const useFarmWeather = (enabled: boolean) =>
  useQuery({ queryKey: ["farm-weather"], queryFn: () => farmCycleApi.weather(), enabled, staleTime: 30 * 60_000, retry: false });

/** Matches a free-text farm region ("Agra, Uttar Pradesh") to a catalog state. */
export function stateFromRegion(region: string | undefined | null, states: string[]) {
  const r = (region ?? "").toLowerCase();
  return states.find((s) => r.includes(s.toLowerCase())) ?? null;
}
