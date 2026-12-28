"""Conditional inferred bilingual SFC / GRAFCET SVG renderer for open-smc2."""

from __future__ import annotations

import html
import re
from dataclasses import dataclass, field

from .ladder_ast import LadderNode, LadderRung, parse_pou_ladder
from .project import PouInfo

_TIMER_TYPES = frozenset({"TON", "TOF", "TP", "TONR"})
_MAX_STAGES = 12

_SFC_I18N: dict[str, dict[str, str]] = {
    "en": {
        "title": "SFC (Inferred)",
        "subtitle": "Derived sequential inference (CASE/latches/timers); not native Sysmac SFC",
        "initial_label": "Initial step",
        "loop_label": "loop / complete",
    },
    "es": {
        "title": "SFC (Inferido)",
        "subtitle": (
            "Inferencia secuencial derivada (CASE/enclavamientos/temporizadores); "
            "no es SFC nativo de Sysmac"
        ),
        "initial_label": "Paso inicial",
        "loop_label": "bucle / completo",
    },
}

_CASE_HEADER_RE = re.compile(r"\bCASE\s+([A-Za-z_][\w.]*)\s+OF\b", re.IGNORECASE)
_CASE_LABEL_RE = re.compile(
    r"^\s*([A-Za-z0-9_.\-#]+(?:\s*,\s*[A-Za-z0-9_.\-#]+)*)\s*:\s*(.*)$"
)
_IF_THEN_RE = re.compile(r"\bIF\s+(.+?)\s+THEN\b", re.IGNORECASE)
_ST_BLOCK_COMMENT_RE = re.compile(r"\(\*.*?\*\)", re.DOTALL)
_ST_LINE_COMMENT_RE = re.compile(r"//[^\n]*")
_ASSIGN_RE = re.compile(r"\b([A-Za-z_][\w.]*)\s*:=\s*([^;]+);", re.IGNORECASE)
_ELSE_RE = re.compile(r"^\s*ELSE\b", re.IGNORECASE)
_END_CASE_RE = re.compile(r"^\s*END_CASE\b", re.IGNORECASE)


@dataclass(slots=True)
class SfcStep:
    id: str
    label: str = ""
    actions: list[str] = field(default_factory=list)


@dataclass(slots=True)
class SfcTransition:
    id: str
    source: str
    target: str
    condition: str = ""


@dataclass(slots=True)
class SfcAction:
    step_id: str
    kind: str
    target: str


@dataclass(slots=True)
class SfcModel:
    initial_step: str = "S0"
    steps: list[SfcStep] = field(default_factory=list)
    transitions: list[SfcTransition] = field(default_factory=list)
    actions: list[SfcAction] = field(default_factory=list)


def _norm_lang(lang: str | None) -> str:
    return "es" if (lang or "en").strip().lower().startswith("es") else "en"


def _esc(value: object) -> str:
    return html.escape(str(value), quote=True)


def _strip_st_comments(source: str) -> str:
    text = _ST_BLOCK_COMMENT_RE.sub("", source)
    return _ST_LINE_COMMENT_RE.sub("", text)


def _parse_st_case_branches(source: str) -> tuple[str, list[tuple[str, str]]] | None:
    """Extract the first top-level ST CASE <state_var> OF block and its branches."""
    cleaned = _strip_st_comments(source)
    match = _CASE_HEADER_RE.search(cleaned)
    if not match:
        return None
    state_var = match.group(1)
    body_text = cleaned[match.end() :]

    branches: list[tuple[str, str]] = []
    cur_label: str | None = None
    cur_lines: list[str] = []
    case_depth = 1
    if_depth = 0

    for raw_line in body_text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        upper = line.upper()

        if _END_CASE_RE.match(line):
            case_depth -= 1
            if case_depth == 0:
                if cur_label is not None:
                    branches.append((cur_label, "\n".join(cur_lines)))
                break
            cur_lines.append(line)
            continue

        if case_depth == 1 and if_depth == 0:
            if _ELSE_RE.match(line):
                if cur_label is not None:
                    branches.append((cur_label, "\n".join(cur_lines)))
                    cur_label = None
                    cur_lines = []
                continue

            lbl_match = _CASE_LABEL_RE.match(line)
            # Avoid mistaking ':=' assignment lines for case labels
            if lbl_match and not lbl_match.group(2).startswith("="):
                if cur_label is not None:
                    branches.append((cur_label, "\n".join(cur_lines)))
                cur_label = lbl_match.group(1).strip()
                remainder = lbl_match.group(2).strip()
                cur_lines = [remainder] if remainder else []
                # Track block nesting on remainder
                rem_upper = remainder.upper()
                if re.search(r"\bCASE\b.+\bOF\b", rem_upper):
                    case_depth += 1
                if re.search(r"\bIF\b", rem_upper) and not re.search(r"\bEND_IF\b", rem_upper):
                    if_depth += 1
                continue

        if re.search(r"\bCASE\b.+\bOF\b", upper):
            case_depth += 1
        if re.search(r"\bIF\b", upper):
            if_depth += 1
        if re.search(r"\bEND_IF\b", upper):
            if_depth = max(0, if_depth - 1)

        if cur_label is not None:
            cur_lines.append(line)

    if len(branches) < 2:
        return None
    return state_var, branches[:_MAX_STAGES]


def _extract_st_case_model(st_source: str, lang_key: str) -> SfcModel | None:
    parsed = _parse_st_case_branches(st_source)
    if parsed is None:
        return None
    state_var, branches = parsed
    state_var_lower = state_var.lower()

    steps: list[SfcStep] = [
        SfcStep(id="S0", label=_SFC_I18N[lang_key]["initial_label"], actions=[])
    ]
    actions: list[SfcAction] = []
    label_to_step: dict[str, str] = {}

    for idx, (lbl, _body) in enumerate(branches, start=1):
        step_id = f"S{idx}"
        label_to_step[lbl.lower()] = step_id
        for part in lbl.split(","):
            label_to_step[part.strip().lower()] = step_id

    transitions: list[SfcTransition] = []
    pending_edges: list[tuple[str, str, str]] = []

    for idx, (lbl, body) in enumerate(branches, start=1):
        step_id = f"S{idx}"
        step_actions: list[str] = []
        current_cond = ""

        for raw_line in body.splitlines():
            line = raw_line.strip()
            if_match = _IF_THEN_RE.search(line)
            if if_match:
                current_cond = if_match.group(1).strip()
            elif re.match(r"^\s*END_IF\b", line, re.IGNORECASE):
                current_cond = ""

            for assign in _ASSIGN_RE.finditer(line):
                lhs = assign.group(1).strip()
                rhs = assign.group(2).strip()
                if lhs.lower() == state_var_lower:
                    target_step = label_to_step.get(rhs.lower())
                    if target_step and target_step != step_id:
                        cond = current_cond or "next"
                        pending_edges.append((step_id, target_step, cond))
                else:
                    rhs_upper = rhs.upper()
                    if rhs_upper == "TRUE":
                        kind = "S"
                    elif rhs_upper == "FALSE":
                        kind = "R"
                    else:
                        kind = "N"
                    action_entry = f"{kind} | {lhs}"
                    if action_entry not in step_actions:
                        step_actions.append(action_entry)
                        actions.append(SfcAction(step_id=step_id, kind=kind, target=lhs))

        steps.append(SfcStep(id=step_id, label=lbl, actions=step_actions))

    # Entry transition from S0 to S1
    transitions.append(
        SfcTransition(id="T1", source="S0", target="S1", condition=state_var)
    )
    t_idx = 2
    seen_edges: set[tuple[str, str]] = set()
    for src, dst, cond in pending_edges:
        if (src, dst) in seen_edges:
            continue
        seen_edges.add((src, dst))
        transitions.append(
            SfcTransition(id=f"T{t_idx}", source=src, target=dst, condition=cond)
        )
        t_idx += 1

    # Ensure sequential fallback chain if branches didn't reference each other explicitly
    if len(transitions) == 1:
        for idx in range(1, len(branches)):
            transitions.append(
                SfcTransition(id=f"T{t_idx}", source=f"S{idx}", target=f"S{idx + 1}", condition="next")
            )
            t_idx += 1

    # Close loop if final step doesn't already transition back
    last_id = steps[-1].id
    if not any(tr.source == last_id for tr in transitions):
        transitions.append(
            SfcTransition(id=f"T{t_idx}", source=last_id, target="S0", condition="complete")
        )
    elif any(tr.source == last_id and tr.target == "S1" for tr in transitions):
        # Remap final->S1 to a loop transition label cleanly handled by renderer
        pass

    return SfcModel(initial_step="S0", steps=steps, transitions=transitions, actions=actions)


def _format_rung_conditions(rung: LadderRung, exclude_var: str = "") -> str:
    """Summarize incoming contacts on a rung as a compact transition condition."""
    parts: list[str] = []
    excl = exclude_var.lower()
    for node in rung.nodes:
        if node.kind == "contact" and node.var:
            if excl and node.var.lower() == excl:
                continue
            prefix = "NOT " if node.negated else ""
            parts.append(f"{prefix}{node.var}")
    return " AND ".join(parts[:2]) if parts else "sequence"


def _all_rungs(pou: PouInfo) -> list[LadderRung]:
    rungs: list[LadderRung] = []
    for _sec_name, sec_rungs in parse_pou_ladder(pou):
        rungs.extend(sec_rungs)
    return rungs


def _extract_ladder_latch_model(rungs: list[LadderRung], lang_key: str) -> SfcModel | None:
    """Extract sequential SFC from Ladder Set/Reset coil latch chains."""
    set_targets: dict[str, LadderRung] = {}
    reset_targets: set[str] = set()

    for rung in rungs:
        has_contact = any(n.kind == "contact" and n.var for n in rung.nodes)
        for node in rung.nodes:
            if node.kind != "coil" or not node.var:
                continue
            if node.set_coil and has_contact:
                set_targets.setdefault(node.var, rung)
            elif node.reset_coil:
                reset_targets.add(node.var)

    # Prefer step bits that have both Set and Reset coils; fall back to >= 2 Set coils
    paired = [name for name in set_targets if name in reset_targets]
    candidates = paired if len(paired) >= 2 else list(set_targets.keys())
    if len(candidates) < 2:
        return None

    selected = candidates[:_MAX_STAGES]
    steps: list[SfcStep] = [
        SfcStep(id="S0", label=_SFC_I18N[lang_key]["initial_label"], actions=[])
    ]
    actions: list[SfcAction] = []
    transitions: list[SfcTransition] = []

    for idx, bit_name in enumerate(selected, start=1):
        step_id = f"S{idx}"
        rung = set_targets[bit_name]
        step_actions = [f"S | {bit_name}"]
        actions.append(SfcAction(step_id=step_id, kind="S", target=bit_name))

        # Include any non-set/non-reset companion coils on the same rung
        for node in rung.nodes:
            if node.kind == "coil" and node.var and node.var != bit_name:
                if node.reset_coil:
                    q = "R"
                elif node.set_coil:
                    q = "S"
                else:
                    q = "N"
                entry = f"{q} | {node.var}"
                if entry not in step_actions:
                    step_actions.append(entry)
                    actions.append(SfcAction(step_id=step_id, kind=q, target=node.var))

        steps.append(SfcStep(id=step_id, label=bit_name, actions=step_actions))
        prev_id = "S0" if idx == 1 else f"S{idx - 1}"
        cond = _format_rung_conditions(rung, exclude_var=bit_name)
        transitions.append(
            SfcTransition(id=f"T{idx}", source=prev_id, target=step_id, condition=cond)
        )

    transitions.append(
        SfcTransition(id=f"T{len(transitions) + 1}", source=steps[-1].id, target="S0", condition="complete")
    )
    return SfcModel(initial_step="S0", steps=steps, transitions=transitions, actions=actions)


def _timer_label(node: LadderNode, fallback_idx: int) -> str:
    if node.var:
        return node.var.strip()
    for pin in node.outputs:
        if pin.var and "." in pin.var:
            return pin.var.split(".", 1)[0].strip()
    base = (node.name or "Timer").strip()
    return f"{base}_{fallback_idx + 1}"


def _timer_outputs(node: LadderNode) -> set[str]:
    outs: set[str] = set()
    if node.var:
        outs.add(f"{node.var}.Q".lower())
    for pin in node.outputs:
        if pin.var:
            outs.add(pin.var.lower())
    return outs


def _extract_timer_chain_model(rungs: list[LadderRung], lang_key: str) -> SfcModel | None:
    """Extract sequential SFC from genuinely chained TON/TOF/TP/TONR timer stages."""
    timers: list[tuple[str, LadderNode, LadderRung]] = []
    for rung in rungs:
        for node in rung.nodes:
            if node.kind in {"fb", "fn"} and (node.name or "").upper() in _TIMER_TYPES:
                timers.append((_timer_label(node, len(timers)), node, rung))

    if len(timers) < 2:
        return None

    # Build directed adjacency keyed by integer index so identical timer names never collide
    adj: dict[int, list[int]] = {i: [] for i in range(len(timers))}
    timer_outs = [_timer_outputs(node) for _, node, _ in timers]

    for src_idx, (_src_lbl, src_node, src_rung) in enumerate(timers):
        src_outs = timer_outs[src_idx]
        for dst_idx, (_dst_lbl, dst_node, dst_rung) in enumerate(timers):
            if src_idx == dst_idx:
                continue
            if dst_rung is src_rung:
                if src_rung.nodes.index(src_node) < src_rung.nodes.index(dst_node):
                    adj[src_idx].append(dst_idx)
                continue
            dst_contacts = {
                n.var.lower() for n in dst_rung.nodes if n.kind == "contact" and n.var
            }
            if src_outs & dst_contacts:
                adj[src_idx].append(dst_idx)

    # Find longest directed chain using DFS
    best_chain: list[int] = []

    def dfs(cur: int, path: list[int]) -> None:
        nonlocal best_chain
        if len(path) >= _MAX_STAGES:
            if len(path) > len(best_chain):
                best_chain = list(path)
            return
        extended = False
        for nxt in adj.get(cur, ()):
            if nxt not in path:
                extended = True
                path.append(nxt)
                dfs(nxt, path)
                path.pop()
        if not extended and len(path) > len(best_chain):
            best_chain = list(path)

    for start_idx in range(len(timers)):
        dfs(start_idx, [start_idx])

    if len(best_chain) < 2:
        return None

    steps: list[SfcStep] = [
        SfcStep(id="S0", label=_SFC_I18N[lang_key]["initial_label"], actions=[])
    ]
    actions: list[SfcAction] = []
    transitions: list[SfcTransition] = []

    for idx, t_idx in enumerate(best_chain, start=1):
        step_id = f"S{idx}"
        lbl, node, rung = timers[t_idx]
        t_type = (node.name or "TON").upper()
        step_actions = [f"N | {lbl} ({t_type})"]
        actions.append(SfcAction(step_id=step_id, kind="N", target=lbl))

        for rnode in rung.nodes:
            if rnode.kind == "coil" and rnode.var:
                entry = f"N | {rnode.var}"
                if entry not in step_actions:
                    step_actions.append(entry)
                    actions.append(SfcAction(step_id=step_id, kind="N", target=rnode.var))

        steps.append(SfcStep(id=step_id, label=lbl, actions=step_actions))
        prev_id = "S0" if idx == 1 else f"S{idx - 1}"
        cond = _format_rung_conditions(rung)
        transitions.append(
            SfcTransition(id=f"T{idx}", source=prev_id, target=step_id, condition=cond)
        )

    transitions.append(
        SfcTransition(id=f"T{len(transitions) + 1}", source=steps[-1].id, target="S0", condition="complete")
    )
    return SfcModel(initial_step="S0", steps=steps, transitions=transitions, actions=actions)


def extract_sfc_model(pou: PouInfo, lang: str = "en") -> SfcModel | None:
    """Conditionally infer an SFC/GRAFCET model when a POU has >= 2 sequential stages."""
    lang_key = _norm_lang(lang)

    if pou.st_source:
        st_model = _extract_st_case_model(pou.st_source, lang_key)
        if st_model is not None:
            return st_model

    if pou.language == "LAD" and (pou.sections or pou.raw_ladder_payload):
        rungs = _all_rungs(pou)
        latch_model = _extract_ladder_latch_model(rungs, lang_key)
        if latch_model is not None:
            return latch_model
        timer_model = _extract_timer_chain_model(rungs, lang_key)
        if timer_model is not None:
            return timer_model

    return None


def render_sfc_svg(model: SfcModel, lang: str = "en") -> str:
    """Render an SfcModel as a bilingual, theme-aware ISA-101.01 SVG."""
    lang_key = _norm_lang(lang)
    t_en = _SFC_I18N["en"]
    t_es = _SFC_I18N["es"]
    t_cur = _SFC_I18N[lang_key]

    # Dynamic even-pixel step width checking both EN and ES initial-step labels
    max_chars = 0
    for step in model.steps:
        if step.id == model.initial_step:
            max_chars = max(
                max_chars,
                len(f"{step.id} · {t_en['initial_label']}"),
                len(f"{step.id} · {t_es['initial_label']}"),
            )
        else:
            max_chars = max(max_chars, len(f"{step.id} · {step.label}"))

    step_w = max(168, max_chars * 9 + 38)
    if step_w % 2:
        step_w += 1
    half_step_w = step_w // 2
    step_height = 58
    top = 114
    gap = 118
    height = top + gap * max(0, len(model.steps) - 1) + 110
    center_x = max(330, half_step_w + 140)
    action_x = center_x + half_step_w + 30
    qual_w = 26
    row_h = 22

    step_actions_parsed: list[list[tuple[str, str]]] = []
    step_action_widths: list[int] = []
    max_right = center_x + half_step_w
    for step in model.steps:
        parsed_actions: list[tuple[str, str]] = []
        for action in step.actions[:3]:
            if " | " in action:
                q, lbl = action.split(" | ", 1)
            elif " " in action:
                q, lbl = action.split(" ", 1)
            else:
                q, lbl = "N", action
            parsed_actions.append((q.strip(), lbl.strip()))
        max_lbl = max((len(lbl) for _, lbl in parsed_actions), default=8)
        action_w = max(166, qual_w + 18 + max_lbl * 7)
        step_actions_parsed.append(parsed_actions)
        step_action_widths.append(action_w)
        if parsed_actions:
            max_right = max(max_right, action_x + action_w)

    width = max(760, max_right + 32)
    step_x = center_x - half_step_w

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" class="logic-svg sfc-svg" viewBox="0 0 {width} {height}" role="img" style="background:var(--svg-bg, #FFFFFF);">',
        '<rect x="0" y="0" width="100%" height="100%" fill="var(--svg-bg, #FFFFFF)"/>',
        "<style>",
        ".sfc-title{font:700 16px ui-sans-serif,system-ui,sans-serif;fill:var(--svg-var-lbl, #1E242B)}",
        ".sfc-sub{font:11px ui-sans-serif,system-ui,sans-serif;fill:var(--svg-pin-lbl, #525D6B)}",
        ".sfc-step{font:700 13px ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;fill:var(--svg-var-lbl, #1E242B)}",
        ".sfc-text{font:11px ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;fill:var(--svg-var-lbl, #1E242B)}",
        ".sfc-qual{font:700 11px ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;fill:var(--svg-var-lbl, #1E242B)}",
        ".sfc-line{stroke:var(--svg-wire, #525D6B);stroke-width:2;fill:none}",
        "</style>",
        f'<text x="24" y="28" class="sfc-title" data-en="{_esc(t_en["title"])}" data-es="{_esc(t_es["title"])}">{_esc(t_cur["title"])}</text>',
        f'<text x="24" y="48" class="sfc-sub" data-en="{_esc(t_en["subtitle"])}" data-es="{_esc(t_es["subtitle"])}">{_esc(t_cur["subtitle"])}</text>',
    ]

    for index, step in enumerate(model.steps):
        y = top + index * gap
        if step.id == model.initial_step:
            init_en = f"{step.id} · {t_en['initial_label']}"
            init_es = f"{step.id} · {t_es['initial_label']}"
            init_cur = f"{step.id} · {t_cur['initial_label']}"
            parts.append(
                f'<rect x="{step_x}" y="{y - 27}" width="{step_w}" height="{step_height}" rx="3" fill="var(--svg-box, #FFFFFF)" stroke="var(--svg-box-stroke, #525D6B)" stroke-width="2"/>'
                f'<rect x="{step_x + 5}" y="{y - 22}" width="{step_w - 10}" height="{step_height - 10}" rx="2" fill="none" stroke="var(--svg-box-stroke, #525D6B)" stroke-width="1"/>'
                f'<text x="{center_x}" y="{y + 7}" text-anchor="middle" class="sfc-step" data-en="{_esc(init_en)}" data-es="{_esc(init_es)}">{_esc(init_cur)}</text>'
            )
        else:
            parts.append(
                f'<rect x="{step_x}" y="{y - 27}" width="{step_w}" height="{step_height}" rx="3" fill="var(--svg-box, #FFFFFF)" stroke="var(--svg-box-stroke, #525D6B)" stroke-width="2"/>'
                f'<text x="{center_x}" y="{y + 7}" text-anchor="middle" class="sfc-step">{_esc(step.id)} · {_esc(step.label)}</text>'
            )
        parsed_actions = step_actions_parsed[index]
        if parsed_actions:
            action_w = step_action_widths[index]
            action_h = row_h * len(parsed_actions)
            action_y = y - action_h // 2
            parts.append(
                f'<line x1="{center_x + half_step_w}" y1="{y}" x2="{action_x}" y2="{y}" class="sfc-line"/>'
                f'<rect x="{action_x}" y="{action_y}" width="{action_w}" height="{action_h}" rx="2" fill="var(--svg-box, #FFFFFF)" stroke="var(--svg-box-stroke, #525D6B)" stroke-width="1.2"/>'
                f'<rect x="{action_x}" y="{action_y}" width="{qual_w}" height="{action_h}" rx="1" fill="var(--svg-box-hdr, #E2E8F0)" stroke="var(--svg-box-stroke, #525D6B)" stroke-width="1"/>'
            )
            for aindex, (qual, lbl) in enumerate(parsed_actions):
                ry = action_y + aindex * row_h
                if aindex > 0:
                    parts.append(
                        f'<line x1="{action_x}" y1="{ry}" x2="{action_x + action_w}" y2="{ry}" stroke="var(--svg-box-stroke, #525D6B)" stroke-width="1"/>'
                    )
                parts.append(
                    f'<text x="{action_x + qual_w // 2}" y="{ry + 15}" text-anchor="middle" class="sfc-qual">{_esc(qual)}</text>'
                    f'<text x="{action_x + qual_w + 8}" y="{ry + 15}" class="sfc-text">{_esc(lbl)}</text>'
                )

    step_index_map = {step.id: i for i, step in enumerate(model.steps)}
    for transition in model.transitions:
        if transition.target == model.initial_step:
            continue
        source_index = step_index_map.get(transition.source)
        target_index = step_index_map.get(transition.target)
        if source_index is None or target_index is None or target_index != source_index + 1:
            continue
        y = top + source_index * gap + gap // 2
        label = transition.condition[:16]
        box_w = max(84, len(label) * 7 + 18)
        label_cx = center_x - 94
        box_x = label_cx - box_w // 2
        parts.append(
            f'<path d="M {center_x} {top + source_index * gap + 31} V {y - 7}" class="sfc-line"/>'
            f'<line x1="{center_x - 48}" y1="{y}" x2="{center_x + 48}" y2="{y}" stroke="var(--svg-wire, #525D6B)" stroke-width="4"/>'
            f'<rect x="{box_x}" y="{y - 12}" width="{box_w}" height="24" rx="3" fill="var(--svg-bg, #FFFFFF)" stroke="var(--svg-box-stroke, #525D6B)"/>'
            f'<text x="{label_cx}" y="{y + 4}" text-anchor="middle" class="sfc-text">{_esc(label)}</text>'
            f'<path d="M {center_x} {y + 7} V {top + target_index * gap - 27}" class="sfc-line"/>'
        )

    if len(model.steps) > 1:
        last_y = top + (len(model.steps) - 1) * gap
        loop_y = top - 45
        s0_top = top - 27
        parts.append(
            f'<path d="M {center_x} {last_y + 31} V {last_y + 55} H 100 V {loop_y} H {center_x} V {s0_top}" class="sfc-line"/>'
            f'<text x="106" y="{loop_y - 6}" class="sfc-text" data-en="{_esc(t_en["loop_label"])}" data-es="{_esc(t_es["loop_label"])}">{_esc(t_cur["loop_label"])}</text>'
        )

    parts.append("</svg>")
    return "".join(parts)


def render_pou_sfc_svg(pou: PouInfo, lang: str = "en") -> str | None:
    """Convenience helper: extract and render an inferred SFC SVG for a POU, or None."""
    model = extract_sfc_model(pou, lang=lang)
    if model is None:
        return None
    return render_sfc_svg(model, lang=lang)
