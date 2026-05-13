"""脱敏操作:mask / hash / generalize / truncate / suppress."""
from __future__ import annotations
import hashlib
import os
import secrets
from dataclasses import dataclass, field
from typing import Any, Dict, List
import pandas as pd

from .address_parser import AddressParser


@dataclass
class Operation:
    field: str
    op: str
    params: Dict[str, Any] = field(default_factory=dict)


class Deidentifier:
    def __init__(self):
        self._addr_parser = AddressParser()
        self.last_summary: List[Dict[str, Any]] = []

    def apply(self, df: pd.DataFrame, operations: List[Operation]) -> pd.DataFrame:
        out = df.copy()
        self.last_summary = []
        for op in operations:
            if op.field not in out.columns and op.op != "suppress":
                continue
            before_sample = (
                str(out[op.field].iloc[0]) if op.field in out.columns and len(out) > 0 else ""
            )
            out = self._apply_one(out, op)
            after_sample = (
                str(out[op.field].iloc[0]) if op.field in out.columns and len(out) > 0 else "<dropped>"
            )
            self.last_summary.append({
                "field": op.field,
                "op": op.op,
                "before": before_sample,
                "after": after_sample,
                "rows_affected": len(df),
            })
        return out

    def _apply_one(self, df: pd.DataFrame, op: Operation) -> pd.DataFrame:
        if op.op == "mask":
            return self._mask(df, op.field, op.params)
        if op.op == "hash":
            return self._hash(df, op.field, op.params)
        if op.op == "generalize":
            return self._generalize(df, op.field, op.params)
        if op.op == "truncate":
            return self._truncate(df, op.field, op.params)
        if op.op == "suppress":
            return df.drop(columns=[op.field], errors="ignore")
        raise ValueError(f"未知操作: {op.op}")

    def _mask(self, df: pd.DataFrame, col: str, params: Dict[str, Any]) -> pd.DataFrame:
        keep_first = params.get("keep_first")
        keep_prefix = params.get("keep_prefix")
        keep_suffix = params.get("keep_suffix")
        mask_char = params.get("mask_char", "*")

        def _do(v: Any) -> str:
            s = "" if pd.isna(v) else str(v)
            if not s:
                return s
            if keep_first is not None:
                return s[:keep_first] + mask_char * max(2, len(s) - keep_first)
            if keep_prefix is not None or keep_suffix is not None:
                p = keep_prefix or 0
                q = keep_suffix or 0
                mid = max(0, len(s) - p - q)
                return s[:p] + mask_char * mid + s[len(s) - q:] if q else s[:p] + mask_char * mid
            return mask_char * len(s)

        df[col] = df[col].map(_do)
        return df

    def _hash(self, df: pd.DataFrame, col: str, params: Dict[str, Any]) -> pd.DataFrame:
        algorithm = params.get("algorithm", "sha256")
        salt = params.get("salt", "auto")
        if salt == "auto":
            # 同一次调用内复用 salt,保证同值同哈希
            salt = secrets.token_hex(16)
        hasher = getattr(hashlib, algorithm)

        def _do(v: Any) -> str:
            s = "" if pd.isna(v) else str(v)
            return hasher((s + salt).encode("utf-8")).hexdigest()

        df[col] = df[col].map(_do)
        return df

    def _generalize(self, df: pd.DataFrame, col: str, params: Dict[str, Any]) -> pd.DataFrame:
        level = params.get("level", "city")  # province / city / district / hour / day / month
        if level in {"province", "city", "district"}:
            df[col] = df[col].astype(str).map(
                lambda v: self._generalize_address(v, level)
            )
        elif level in {"hour", "day", "month"}:
            df[col] = pd.to_datetime(df[col], errors="coerce").dt.strftime(
                {"hour": "%Y-%m-%d %H:00", "day": "%Y-%m-%d", "month": "%Y-%m"}[level]
            ).fillna(df[col])
        return df

    def _truncate(self, df: pd.DataFrame, col: str, params: Dict[str, Any]) -> pd.DataFrame:
        keep = int(params.get("keep", 4))
        df[col] = df[col].astype(str).str.slice(0, keep)
        return df

    def _generalize_address(self, address: str, level: str) -> str:
        """Generalize address with post-fix for AddressParser regex quirk.

        AddressParser's city regex is non-greedy and matches the first of 市/州/盟,
        so '福建省福州市鼓楼区...' (after stripping '福建') yields city='省福州' instead
        of '省福州市'. Post-fix: if the result + '市' is a valid substring of the
        original address, append '市'.
        """
        result = self._addr_parser.generalize(address, level)
        if level in {"city", "district"} and result and not result.endswith("市"):
            candidate = result + "市"
            if candidate in address:
                result = candidate
        return result
