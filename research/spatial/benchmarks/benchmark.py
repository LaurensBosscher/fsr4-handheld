#!/usr/bin/env python3
"""Cross12 spatial scaling quality/performance/CGVQM verification runner.

See README.md beside this file for environment overrides and output layout.
Standard entry point: research/spatial/benchmarks/run.sh [--full-cgvqm] [--sharpness-cgvqm]
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import platform
import re
import shlex
import shutil
import statistics
import subprocess
import sys
import time
import traceback
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
BENCH_DIR = ROOT / "research/spatial/benchmarks"
CGVQM_DIR = ROOT / "research/spatial/cgvqm"
COMMITTED_CGVQM = ROOT / "results/spatial/cgvqm"

CLI_ENV = {
    "DISABLE_MAKO": "1",
    "DISABLE_MAKO_SPATIAL_SCALING": "1",
    "DISABLE_VKBASALT": "1",
}

RATIOS = [
    {"label": "1.5", "aliases": ["1.5", "1.5x", "3:2", "3/2"], "factor": "1.5", "numerator": 3, "denominator": 2},
    {"label": "2", "aliases": ["2", "2x", "2:1", "2/1"], "factor": "2", "numerator": 2, "denominator": 1},
    {"label": "4:3", "aliases": ["4:3", "4/3", "1.3333333", "1.3333333333", "1.333333", "1.3333333x"], "factor": "1.3333333", "numerator": 4, "denominator": 3},
    {"label": "1.25", "aliases": ["1.25", "1.25x", "5:4", "5/4"], "factor": "1.25", "numerator": 5, "denominator": 4},
    {"label": "1.2", "aliases": ["1.2", "1.2x", "6:5", "6/5"], "factor": "1.2", "numerator": 6, "denominator": 5},
]

METHOD_SPECS = {
    "cross12": {"cli_method": "cross12", "fp_arg": "--no-fp16", "precision": "fp32", "sharpness": "base"},
    "cross12-fp16": {"cli_method": "cross12", "fp_arg": "-a", "precision": "cross12-fp16-auto", "sharpness": "base"},
    "cross12-smaa": {"cli_method": "cross12-smaa", "fp_arg": "--no-fp16", "precision": "fp32", "sharpness": "base"},
    "cross12-smaa-fp16": {"cli_method": "cross12-smaa", "fp_arg": "-a", "precision": "cross12-fp16-auto", "sharpness": "base"},
    "cross12-sharp": {"cli_method": "cross12", "fp_arg": "--no-fp16", "precision": "fp32", "sharpness": "cross12-sharp"},
    "cross12-sharp-fp16": {"cli_method": "cross12", "fp_arg": "-a", "precision": "cross12-fp16-auto", "sharpness": "cross12-sharp"},
    "cross12-sharp-smaa": {"cli_method": "cross12-smaa", "fp_arg": "--no-fp16", "precision": "fp32", "sharpness": "cross12-sharp"},
    "cross12-sharp-smaa-fp16": {"cli_method": "cross12-smaa", "fp_arg": "-a", "precision": "cross12-fp16-auto", "sharpness": "cross12-sharp"},
    "mako-fp32": {"cli_method": "mako", "fp_arg": "--no-fp16", "precision": "fp32", "sharpness": "base"},
    "mako-fp16": {"cli_method": "mako", "fp_arg": "-a", "precision": "fp16", "sharpness": "base"},
    "mako-s08-fp32": {"cli_method": "mako", "fp_arg": "--no-fp16", "precision": "fp32", "sharpness": "mako-default"},
    "mako-s08-fp16": {"cli_method": "mako", "fp_arg": "-a", "precision": "fp16", "sharpness": "mako-default"},
}

PAIR_COMPARISONS = [
    ("cross12", "mako-fp32"),
    ("cross12", "mako-fp16"),
    ("cross12-fp16", "mako-fp16"),
    ("cross12-fp16", "mako-fp32"),
    ("cross12-smaa", "mako-fp32"),
    ("cross12-smaa", "mako-fp16"),
    ("cross12-smaa-fp16", "mako-fp16"),
    ("cross12-smaa-fp16", "mako-fp32"),
    ("cross12-smaa", "cross12"),
    ("cross12-smaa-fp16", "cross12-fp16"),
    ("cross12-sharp", "cross12"),
    ("cross12-sharp-fp16", "cross12-fp16"),
    ("cross12-sharp-smaa", "cross12-smaa"),
    ("cross12-sharp-smaa-fp16", "cross12-smaa-fp16"),
    ("cross12-sharp", "mako-s08-fp16"),
    ("cross12-sharp-fp16", "mako-s08-fp16"),
    ("mako-fp32", "mako-fp16"),
    ("mako-s08-fp32", "mako-fp32"),
    ("mako-s08-fp16", "mako-fp16"),
]

SIZE_ALIASES = {
    "1200p": ("1920", "1200"),
    "1080p": ("1920", "1080"),
    "1440p": ("2560", "1440"),
    "4k": ("3840", "2160"),
    "2160p": ("3840", "2160"),
}

QUALITY_FIELDS = [
    "ratio", "factor", "numerator", "denominator", "output_width", "output_height",
    "source_width", "source_height", "method", "cli_method", "precision", "scene",
    "scene_time", "sharpness", "exit_code", "result", "mean_absolute_error",
    "focus_region_error", "severe_focus_error_fraction", "fine_detail_error",
    "gpu", "duration_s", "log_file", "failure_reason",
]

TIMING_FIELDS = [
    "repeat", "sequence", "ratio", "factor", "numerator", "denominator",
    "output_name", "width", "height", "source_width", "source_height", "method",
    "cli_method", "precision", "sharpness", "samples", "warmup_ms",
    "warmup_iters", "exit_code", "result", "median_gpu_us", "p95_gpu_us",
    "min_gpu_us", "max_gpu_us", "cv_percent", "presentation_transport", "gpu",
    "duration_s", "log_file", "failure_reason",
]

SUMMARY_FIELDS = [
    "ratio", "factor", "numerator", "denominator", "output_name", "width", "height",
    "source_width", "source_height", "method", "cli_method", "precision", "sharpness", "repeats",
    "median_gpu_us", "min_gpu_us", "max_gpu_us", "mean_gpu_us", "stdev_gpu_us",
    "presentation_transport", "gpu",
]

PAIR_SUMMARY_FIELDS = [
    "ratio", "factor", "output_name", "width", "height", "left_method",
    "right_method", "left_sharpness", "right_sharpness", "repeats",
    "left_gpu_us_median", "right_gpu_us_median", "delta_us_median",
    "ratio_left_over_right_median", "ratio_min", "ratio_max",
]

CGVQM_FIELDS = ["check", "status", "detail", "log_file"]
SHARPNESS_LEVELS = ["0", "0.1", "0.2", "0.4", "0.8"]


class VerifyError(RuntimeError):
    pass


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def split_list(value: str) -> list[str]:
    return [part for part in re.split(r"[\s,]+", value.strip()) if part]


def env_bool(name: str, default: bool) -> bool:
    raw = os.environ.get(name)
    if raw is None:
        return default
    return raw.strip().lower() not in {"0", "false", "no", "off", ""}


def method_sharpness(cfg: dict, method: str) -> str:
    mode = METHOD_SPECS[method].get("sharpness", "base")
    if mode == "cross12-sharp":
        return cfg["sharp_level"]
    if mode == "mako-default":
        return cfg["mako_sharp_level"]
    return cfg["sharpness"]


def expected_precision(spec: dict, ratio: dict) -> str:
    precision = spec["precision"]
    if precision == "cross12-fp16-auto":
        # Cross12 only selects FP16 for the 1.5x pair kernel; the other exact
        # ratios stay FP32. A 1.5x run must actually report FP16 so the
        # production fast path is covered rather than silently falling back.
        return "fp16" if ratio["label"] == "1.5" else "fp32"
    return precision


def sharpness_matches(actual_text: str, expected: str) -> bool:
    try:
        return abs(float(actual_text) - float(expected)) < 1e-4
    except (TypeError, ValueError):
        return False


def parse_ratio(token: str) -> dict:
    norm = token.strip().lower()
    for ratio in RATIOS:
        if norm in ratio["aliases"]:
            return dict(ratio)
    try:
        value = float(norm)
    except ValueError:
        value = None
    if value is not None:
        for ratio in RATIOS:
            if abs(value - float(ratio["factor"])) < 5e-4:
                return dict(ratio)
    raise VerifyError(f"unsupported ratio {token!r}; expected one of 1.5, 2, 4:3 (1.3333333), 1.25, 1.2")


def parse_size(token: str) -> dict:
    norm = token.strip().lower()
    if norm in SIZE_ALIASES:
        width, height = SIZE_ALIASES[norm]
        name = {"2160p": "4K"}.get(norm, norm if norm == "4k" else norm)
        if norm == "4k":
            name = "4K"
        return {"name": name, "width": int(width), "height": int(height)}
    m = re.fullmatch(r"(\d+)x(\d+)", norm)
    if m:
        w, h = int(m.group(1)), int(m.group(2))
        if w <= 0 or h <= 0:
            raise VerifyError(f"invalid size {token!r}")
        return {"name": f"{w}x{h}", "width": w, "height": h}
    raise VerifyError(f"unsupported size {token!r}; use 1200p, 1080p, 1440p, 4K, or WxH")


def exact_source(width: int, height: int, numerator: int) -> tuple[int, int] | None:
    if width % numerator != 0 or height % numerator != 0:
        return None
    denom = numerator - 1
    sw = width // numerator * denom
    sh = height // numerator * denom
    if sw <= 0 or sh <= 0:
        return None
    return sw, sh


def slugify(value: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "-", value).strip("-")


def csv_append(path: Path, fields: list[str], row: dict) -> None:
    exists = path.exists() and path.stat().st_size > 0
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields, extrasaction="ignore")
        if not exists:
            writer.writeheader()
        writer.writerow({k: row.get(k, "") for k in fields})


def csv_write(path: Path, fields: list[str], rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


class Tee:
    def __init__(self, *streams):
        self.streams = streams

    def write(self, data):
        for stream in self.streams:
            stream.write(data)
            stream.flush()
        return len(data)

    def flush(self):
        for stream in self.streams:
            stream.flush()


class Runner:
    def __init__(self, cfg: dict, run_dir: Path):
        self.cfg = cfg
        self.run_dir = run_dir
        self.log_dir = run_dir / "logs"
        self.log_dir.mkdir(parents=True, exist_ok=True)
        self.commands_log = self.log_dir / "commands.log"
        self.commands_log.write_text("")
        self.ssh_base = self.build_ssh_base()
        self.scp_base = self.build_scp_base()

    def build_ssh_base(self) -> list[str]:
        cmd = ["ssh", "-o", "ConnectTimeout=10", "-o", "BatchMode=yes",
               "-o", "ServerAliveInterval=15", "-o", "ServerAliveCountMax=3"]
        port = os.environ.get("BENCH_SSH_PORT")
        if port:
            cmd += ["-p", port]
        extra = os.environ.get("BENCH_SSH_OPTS")
        if extra:
            cmd += shlex.split(extra)
        return cmd

    def build_scp_base(self) -> list[str]:
        cmd = ["scp", "-q", "-o", "ConnectTimeout=10", "-o", "BatchMode=yes"]
        port = os.environ.get("BENCH_SSH_PORT")
        if port:
            cmd += ["-P", port]
        extra = os.environ.get("BENCH_SSH_OPTS")
        if extra:
            cmd += shlex.split(extra)
        return cmd

    def local_cli_env(self) -> dict:
        env = os.environ.copy()
        env.update(CLI_ENV)
        return env

    def cli_command(self, args: list[str]) -> tuple[list[str], str]:
        if self.cfg["device_host"] == "local":
            cli = self.cfg["mako_cli"]
            cmd = [cli] + args
            display = "env " + " ".join(f"{k}={v}" for k, v in CLI_ENV.items()) + " " + shlex.join(cmd)
            return cmd, display
        cli = self.cfg["remote_bin"]
        remote = "cd \"$HOME\" && env " + " ".join(
            f"{k}={v}" for k, v in CLI_ENV.items()
        ) + " " + shlex.quote(cli) + " " + " ".join(shlex.quote(a) for a in args)
        display = "ssh " + self.cfg["device_host"] + " " + remote
        return self.ssh_base + [self.cfg["device_host"], remote], display

    def shell_command(self, args: list[str], env: dict | None = None) -> tuple[list[str], str]:
        if self.cfg["device_host"] == "local":
            return args, shlex.join(args)
        remote = " ".join(shlex.quote(a) for a in args)
        return self.ssh_base + [self.cfg["device_host"], remote], "ssh " + self.cfg["device_host"] + " " + remote

    def run(self, cmd: list[str], display: str, log_path: Path, env: dict | None = None,
            cwd: Path | None = None) -> tuple[int, str, float]:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        start_wall = utc_now()
        start = time.monotonic()
        print(f"\n$ {display}", flush=True)
        with open(self.commands_log, "a") as cl:
            cl.write(f"[{start_wall}] start: {display}\n")
        lines: list[str] = []
        with open(log_path, "w", encoding="utf-8", errors="replace") as lf:
            try:
                proc = subprocess.Popen(
                    cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                    text=True, errors="replace", bufsize=1, env=env, cwd=cwd,
                )
                assert proc.stdout is not None
                for line in proc.stdout:
                    lines.append(line)
                    sys.stdout.write(line)
                    lf.write(line)
                rc = proc.wait()
            except Exception as exc:
                msg = f"failed to launch command: {exc}\n"
                lines.append(msg)
                sys.stdout.write(msg)
                lf.write(msg)
                rc = 127
        duration = time.monotonic() - start
        end_wall = utc_now()
        with open(self.commands_log, "a") as cl:
            cl.write(
                f"[{end_wall}] exit={rc} duration_s={duration:.3f} log={log_path.relative_to(self.run_dir)}: {display}\n"
            )
        sys.stdout.flush()
        return rc, "".join(lines), duration


def write_environment(runner: Runner, cfg: dict, meta: dict) -> None:
    lines = [
        f"run_id={cfg['run_id']}",
        f"started_utc={meta['started_utc']}",
        f"repo={ROOT}",
        f"repo_git_commit={meta.get('repo_git_commit', '')}",
        f"hostname={platform.node()}",
        f"uname={platform.uname()}",
        f"python={sys.version.replace(os.linesep, ' ')}",
        f"device_host={cfg['device_host']}",
        f"execution_mode={meta['execution_mode']}",
        f"mako_cli={cfg['mako_cli']}",
        f"mako_cli_sha256={meta.get('cli_sha256', '')}",
        f"mako_cli_mtime_utc={meta.get('cli_mtime_utc', '')}",
        f"remote_bin={cfg['remote_bin']}",
        f"remote_sha256={meta.get('remote_sha256', '')}",
        f"vk_icd_filenames={os.environ.get('VK_ICD_FILENAMES', '')}",
        f"bench_output_dir={cfg['output_dir']}",
        f"bench_ratios={cfg['ratios_raw']}",
        f"bench_sizes={cfg['sizes_raw']}",
        f"bench_methods={cfg['methods_raw']}",
        f"bench_quality_methods={cfg['quality_methods_raw']}",
        f"bench_repeats={cfg['repeats']}",
        f"bench_samples={cfg['samples']}",
        f"bench_warmup_ms={cfg['warmup_ms']}",
        f"bench_warmup_iters={cfg['warmup_iters']}",
        f"bench_sharpness={cfg['sharpness']}",
        f"bench_sharp_level={cfg['sharp_level']}",
        f"bench_mako_sharp_level={cfg['mako_sharp_level']}",
        f"bench_quality_width={cfg['quality_width']}",
        f"bench_quality_height={cfg['quality_height']}",
        f"bench_quality_sharpness_levels={cfg['quality_sharpness_raw']}",
        f"bench_scene={cfg['scene']}",
        f"bench_scene_time={cfg['scene_time']}",
        f"bench_gpu={cfg['gpu']}",
        f"bench_prewarm={cfg['prewarm']}",
        f"bench_cgvqm_mode={cfg['cgvqm_mode']}",
        f"bench_cgvqm_workspace={cfg['cgvqm_workspace']}",
        f"bench_cgvqm_python={cfg['cgvqm_python']}",
        f"bench_cgvqm_scene={cfg['cgvqm_scene']}",
        f"full_cgvqm_requested={cfg['full_cgvqm']}",
    ]
    (runner.run_dir / "environment.txt").write_text("\n".join(lines) + "\n")


def prepare_execution(runner: Runner, cfg: dict, meta: dict) -> None:
    local_cli = Path(cfg["mako_cli"]).expanduser()
    if not local_cli.is_file():
        raise VerifyError(f"MAKO CLI not found: {local_cli}")
    if not os.access(local_cli, os.X_OK):
        raise VerifyError(f"MAKO CLI is not executable: {local_cli}")
    meta["cli_sha256"] = sha256_file(local_cli)
    meta["cli_mtime_utc"] = datetime.fromtimestamp(local_cli.stat().st_mtime, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    cfg["mako_cli"] = str(local_cli)

    # Repo revision and MAKO source revision for provenance (read-only).
    rc, out, _ = runner.run(
        ["git", "-C", str(ROOT), "rev-parse", "HEAD"],
        "git -C repo rev-parse HEAD", runner.run_dir / "logs/repo-rev.log",
    )
    if rc == 0:
        meta["repo_git_commit"] = out.strip()
    mako_dir = Path.home() / "dev/MAKO"
    if mako_dir.exists():
        rc, out, _ = runner.run(
            ["git", "-C", str(mako_dir), "rev-parse", "HEAD"],
            "git -C ~/dev/MAKO rev-parse HEAD", runner.run_dir / "logs/mako-rev.log",
        )
        if rc == 0:
            meta["mako_git_commit"] = out.strip()

    if cfg["device_host"] == "local":
        meta["execution_mode"] = "local"
        meta["remote_sha256"] = meta["cli_sha256"]
        # Local device info (GPU/ICD selection is visible in quality/profile logs).
        info_cmd = [
            "bash", "-lc",
            "echo host=$(hostname); uname -a; cat /etc/os-release 2>/dev/null | head -8; "
            "echo DRM:; for c in /sys/class/drm/card*/device/product_name; do [ -e \"$c\" ] && echo \"$c: $(cat \"$c\")\"; done; "
            "echo power_supply:; for p in /sys/class/power_supply/*; do [ -d \"$p\" ] || continue; "
            "echo \"$(basename \"$p\"): status=$(cat \"$p/status\" 2>/dev/null) capacity=$(cat \"$p/capacity\" 2>/dev/null) online=$(cat \"$p/online\" 2>/dev/null)\"; done; true",
        ]
        runner.run(info_cmd, "local device environment probe", runner.run_dir / "logs/device-info.log")
        return

    # Remote SSH device: verify reachability, copy a fresh binary, and run device probe.
    host = cfg["device_host"]
    remote_bin = cfg["remote_bin"]
    rc, out, _ = runner.run(
        runner.ssh_base + [host, "echo connected; hostname; uname -a"],
        f"ssh {host} 'echo connected; hostname; uname -a'",
        runner.run_dir / "logs/ssh-check.log",
    )
    if rc != 0:
        raise VerifyError(f"cannot reach device {host} by SSH (exit {rc}); see logs/ssh-check.log")

    parent = os.path.dirname(remote_bin) or "."
    mkdir_cmd = f"mkdir -p {shlex.quote(parent)}"
    rc, out, _ = runner.run(
        runner.ssh_base + [host, mkdir_cmd],
        f"ssh {host} {mkdir_cmd}", runner.run_dir / "logs/remote-mkdir.log",
    )
    if rc != 0:
        raise VerifyError(f"failed to create remote directory for {remote_bin}: exit {rc}")

    scp_cmd = runner.scp_base + [str(Path(cfg["mako_cli"])), f"{host}:{remote_bin}"]
    rc, out, _ = runner.run(
        scp_cmd, f"scp {cfg['mako_cli']} {host}:{remote_bin}",
        runner.run_dir / "logs/copy-cli.log",
    )
    if rc != 0:
        raise VerifyError(f"failed to copy fresh MAKO CLI to device: exit {rc}")

    sha_cmd = f"chmod +x {shlex.quote(remote_bin)} && sha256sum {shlex.quote(remote_bin)}"
    rc, out, _ = runner.run(
        runner.ssh_base + [host, sha_cmd],
        f"ssh {host} {sha_cmd}", runner.run_dir / "logs/remote-sha256.log",
    )
    if rc != 0:
        raise VerifyError(f"failed to chmod/hash remote CLI: exit {rc}")
    m_sha = re.search(r"([0-9a-f]{64})", out)
    if not m_sha or m_sha.group(1) != meta["cli_sha256"]:
        raise VerifyError(
            f"fresh remote CLI SHA-256 mismatch: local {meta['cli_sha256']}, remote {out.strip()}"
        )
    meta["remote_sha256"] = m_sha.group(1)
    meta["execution_mode"] = "ssh"
    info_cmd = (
        "echo host=$(hostname); uname -a; cat /etc/os-release 2>/dev/null | head -8; "
        "echo DRM:; for c in /sys/class/drm/card*/device/product_name; do [ -e \"$c\" ] && echo \"$c: $(cat \"$c\")\"; done; "
        "echo power_supply:; for p in /sys/class/power_supply/*; do [ -d \"$p\" ] || continue; "
        "echo \"$(basename \"$p\"): status=$(cat \"$p/status\" 2>/dev/null) capacity=$(cat \"$p/capacity\" 2>/dev/null) online=$(cat \"$p/online\" 2>/dev/null)\"; done; true"
    )
    runner.run(
        runner.ssh_base + [host, info_cmd],
        f"ssh {host} device environment probe", runner.run_dir / "logs/device-info.log",
    )


def parse_quality_output(text: str) -> dict:
    data: dict[str, str] = {}
    m = re.search(r"^MAKO quality result:\s*(PASS|FAIL)\b.*?scene=(\S+)", text, re.M)
    if m:
        data["result"] = m.group(1)
        data["scene"] = m.group(2)
    for key, pattern in [
        ("method", r"^\s+method:\s*(\S+)"),
        ("precision", r"^\s+spatial precision:\s*(\S+)"),
        ("factor", r"^\s+factor:\s*(\S+)"),
        ("sharpness", r"^\s+sharpness:\s*(\S+)"),
        ("extent", r"^\s+extent:\s*(\S+\s*->\s*\S+)"),
        ("gpu", r"^\s+GPU:\s*(.+?)\s*$"),
        ("mean_absolute_error", r"^\s+mean absolute error:\s*([\d.]+)\s*/"),
        ("focus_region_error", r"^\s+focus-region error:\s*([\d.]+)\s*/"),
        ("severe_focus_error_fraction", r"^\s+severe focus-error fraction:\s*([\d.]+)\s*/"),
        ("fine_detail_error", r"^\s+fine-detail error:\s*([\d.]+)\s*/"),
    ]:
        mm = re.search(pattern, text, re.M)
        if mm:
            data[key] = mm.group(1).strip()
    return data


def quality_row_from_log(run_dir: Path, cfg: dict, ratio: dict, method: str,
                         sharpness: str, log_path: Path, rc: int, text: str,
                         duration: float, src: tuple[int, int]) -> dict:
    spec = METHOD_SPECS[method]
    parsed = parse_quality_output(text)
    failures: list[str] = []
    if rc != 0:
        failures.append(f"exit_code={rc}")
    if parsed.get("result") != "PASS":
        failures.append(f"result={parsed.get('result', 'missing')}")
    if parsed.get("method") != spec["cli_method"]:
        failures.append(f"method={parsed.get('method', 'missing')} expected={spec['cli_method']}")
    expected_prec = expected_precision(spec, ratio)
    if parsed.get("precision") != expected_prec:
        failures.append(f"precision={parsed.get('precision', 'missing')} expected={expected_prec}")
    if not sharpness_matches(parsed.get("sharpness", ""), sharpness):
        failures.append(f"sharpness={parsed.get('sharpness', 'missing')} expected={sharpness}")
    expected_extent = f"{src[0]}x{src[1]} -> {cfg['quality_width']}x{cfg['quality_height']}"
    if parsed.get("extent") != expected_extent:
        failures.append(f"extent={parsed.get('extent', 'missing')} expected={expected_extent}")
    if re.search(r"fell back to", text, re.I):
        failures.append("unexpected method fallback reported")
    for key in ("mean_absolute_error", "focus_region_error",
                "severe_focus_error_fraction", "fine_detail_error"):
        if key not in parsed:
            failures.append(f"missing metric {key}")
    failure_reason = "; ".join(failures)
    row = {
        "ratio": ratio["label"],
        "factor": ratio["factor"],
        "numerator": ratio["numerator"],
        "denominator": ratio["denominator"],
        "output_width": cfg["quality_width"],
        "output_height": cfg["quality_height"],
        "source_width": src[0],
        "source_height": src[1],
        "method": method,
        "cli_method": spec["cli_method"],
        "precision": parsed.get("precision", ""),
        "scene": cfg["scene"],
        "scene_time": cfg["scene_time"],
        "sharpness": sharpness,
        "exit_code": rc,
        "result": "PASS" if not failures else "FAIL",
        "mean_absolute_error": parsed.get("mean_absolute_error", ""),
        "focus_region_error": parsed.get("focus_region_error", ""),
        "severe_focus_error_fraction": parsed.get("severe_focus_error_fraction", ""),
        "fine_detail_error": parsed.get("fine_detail_error", ""),
        "gpu": parsed.get("gpu", ""),
        "duration_s": f"{duration:.3f}",
        "log_file": str(log_path.relative_to(run_dir)),
        "failure_reason": failure_reason,
    }
    return row


def run_quality(runner: Runner, cfg: dict) -> list[dict]:
    run_dir = runner.run_dir
    logs_dir = run_dir / "quality" / "logs"
    logs_dir.mkdir(parents=True, exist_ok=True)
    csv_path = run_dir / "quality" / "quality.csv"
    csv_write(csv_path, QUALITY_FIELDS, [])
    rows: list[dict] = []
    for ratio in cfg["ratios"]:
        src = exact_source(cfg["quality_width"], cfg["quality_height"], ratio["numerator"])
        if src is None:
            raise VerifyError(
                f"quality extent {cfg['quality_width']}x{cfg['quality_height']} is not an exact "
                f"{ratio['label']} output (must be divisible by {ratio['numerator']}); "
                "use 1920x1200 for all five supported ratios"
            )
        for method in cfg["quality_methods"]:
            spec = METHOD_SPECS[method]
            for sharpness in cfg["quality_sharpness_levels"]:
                args = [
                    "spatial-quality-regression", "-m", spec["cli_method"],
                    "-w", str(cfg["quality_width"]), "-h", str(cfg["quality_height"]),
                    "-f", ratio["factor"], "-s", str(sharpness),
                    "-t", str(cfg["scene_time"]), "-c", cfg["scene"], spec["fp_arg"],
                ]
                if cfg["gpu"]:
                    args += ["-g", cfg["gpu"]]
                log_path = logs_dir / (
                    f"{slugify(ratio['label'])}-{method}-s{slugify(str(sharpness))}.log"
                )
                cmd, display = runner.cli_command(args)
                rc, out, duration = runner.run(
                    cmd, display, log_path,
                    env=runner.local_cli_env() if runner.cfg["device_host"] == "local" else None,
                )
                if runner.cfg["device_host"] != "local" and rc == 255:
                    raise VerifyError(
                        f"SSH transport failure during quality {ratio['label']} {method} s={sharpness}"
                    )
                row = quality_row_from_log(
                    run_dir, cfg, ratio, method, str(sharpness), log_path, rc, out, duration, src
                )
                csv_append(csv_path, QUALITY_FIELDS, row)
                rows.append(row)
                print(
                    f"quality {ratio['label']} {method} s={sharpness}: "
                    f"{row['result']} ({row['failure_reason'] or 'ok'})",
                    flush=True,
                )
    return rows


def parse_profile_output(text: str) -> dict:
    data: dict[str, str] = {}
    m = re.search(r"^MAKO spatial GPU profile:\s*(PASS|FAIL)\b.*?schema=(\d+)", text, re.M)
    if m:
        data["result"] = m.group(1)
        data["schema"] = m.group(2)
    for key, pattern in [
        ("method", r"^\s+method:\s*(\S+)"),
        ("precision", r"^\s+spatial precision:\s*(\S+)"),
        ("factor", r"^\s+factor:\s*(\S+)"),
        ("sharpness", r"^\s+sharpness:\s*(\S+)"),
        ("extent", r"^\s+extent:\s*(\S+\s*->\s*\S+)"),
        ("gpu", r"^\s+GPU:\s*(.+?)\s*$"),
        ("presentation_transport", r"^\s+presentation transport:\s*(.+?)\s*$"),
        ("median_gpu_us", r"^\s+gpu-time median us:\s*([\d.]+)"),
        ("p95_gpu_us", r"^\s+gpu-time p95 us:\s*([\d.]+)"),
        ("min_gpu_us", r"^\s+gpu-time minimum us:\s*([\d.]+)"),
        ("max_gpu_us", r"^\s+gpu-time maximum us:\s*([\d.]+)"),
        ("cv_percent", r"^\s+gpu-time cv percent:\s*([\d.]+)"),
    ]:
        mm = re.search(pattern, text, re.M)
        if mm:
            data[key] = mm.group(1).strip()
    return data


def profile_row_from_log(run_dir: Path, cfg: dict, repeat: int, seq: int, cell: dict,
                         ratio: dict, method: str, sharpness: str, log_path: Path,
                         rc: int, text: str, duration: float) -> dict:
    spec = METHOD_SPECS[method]
    parsed = parse_profile_output(text)
    failures: list[str] = []
    if rc != 0:
        failures.append(f"exit_code={rc}")
    if parsed.get("result") != "PASS":
        failures.append(f"result={parsed.get('result', 'missing')}")
    if parsed.get("method") != spec["cli_method"]:
        failures.append(f"method={parsed.get('method', 'missing')} expected={spec['cli_method']}")
    expected_prec = expected_precision(spec, ratio)
    if parsed.get("precision") != expected_prec:
        failures.append(f"precision={parsed.get('precision', 'missing')} expected={expected_prec}")
    if not sharpness_matches(parsed.get("sharpness", ""), sharpness):
        failures.append(f"sharpness={parsed.get('sharpness', 'missing')} expected={sharpness}")
    expected_extent = f"{cell['source_width']}x{cell['source_height']} -> {cell['width']}x{cell['height']}"
    if parsed.get("extent") != expected_extent:
        failures.append(f"extent={parsed.get('extent', 'missing')} expected={expected_extent}")
    if re.search(r"fell back to", text, re.I):
        failures.append("unexpected method fallback reported")
    for key in ("median_gpu_us", "p95_gpu_us", "min_gpu_us", "max_gpu_us"):
        if key not in parsed:
            failures.append(f"missing {key}")
    if "median_gpu_us" in parsed:
        try:
            if float(parsed["median_gpu_us"]) <= 0:
                failures.append("non-positive median_gpu_us")
        except ValueError:
            failures.append(f"non-numeric median_gpu_us={parsed.get('median_gpu_us')}")
    row = {
        "repeat": repeat,
        "sequence": seq,
        "ratio": ratio["label"],
        "factor": ratio["factor"],
        "numerator": ratio["numerator"],
        "denominator": ratio["denominator"],
        "output_name": cell["output_name"],
        "width": cell["width"],
        "height": cell["height"],
        "source_width": cell["source_width"],
        "source_height": cell["source_height"],
        "method": method,
        "cli_method": spec["cli_method"],
        "precision": parsed.get("precision", ""),
        "sharpness": sharpness,
        "samples": cfg["samples"],
        "warmup_ms": cfg["warmup_ms"],
        "warmup_iters": cfg["warmup_iters"],
        "exit_code": rc,
        "result": "PASS" if not failures else "FAIL",
        "median_gpu_us": parsed.get("median_gpu_us", ""),
        "p95_gpu_us": parsed.get("p95_gpu_us", ""),
        "min_gpu_us": parsed.get("min_gpu_us", ""),
        "max_gpu_us": parsed.get("max_gpu_us", ""),
        "cv_percent": parsed.get("cv_percent", ""),
        "presentation_transport": parsed.get("presentation_transport", ""),
        "gpu": parsed.get("gpu", ""),
        "duration_s": f"{duration:.3f}",
        "log_file": str(log_path.relative_to(run_dir)),
        "failure_reason": "; ".join(failures),
    }
    return row


def run_profile(runner: Runner, cfg: dict) -> list[dict]:
    run_dir = runner.run_dir
    logs_dir = run_dir / "profile" / "logs"
    logs_dir.mkdir(parents=True, exist_ok=True)
    raw_path = run_dir / "profile" / "timings.csv"
    csv_write(raw_path, TIMING_FIELDS, [])

    cells: list[dict] = []
    skipped: list[dict] = []
    for ratio in cfg["ratios"]:
        for size in cfg["sizes"]:
            src = exact_source(size["width"], size["height"], ratio["numerator"])
            if src is None:
                skipped.append({
                    "ratio": ratio["label"], "factor": ratio["factor"],
                    "output_name": size["name"], "width": size["width"], "height": size["height"],
                    "reason": f"{size['width']}x{size['height']} not divisible by {ratio['numerator']} for exact {ratio['label']} ratio",
                })
                continue
            cells.append({
                "ratio": ratio, "size": size, "output_name": size["name"],
                "width": size["width"], "height": size["height"],
                "source_width": src[0], "source_height": src[1],
            })
    if not cells:
        raise VerifyError("no exact ratio/size cells applicable for the selected BENCH_RATIOS/BENCH_SIZES")
    with open(run_dir / "profile" / "plan.json", "w") as fh:
        json.dump({
            "ratios": cfg["ratios"], "sizes": cfg["sizes"], "methods": cfg["methods"],
            "method_sharpness": {m: method_sharpness(cfg, m) for m in cfg["methods"]},
            "repeats": cfg["repeats"], "cells": [
                {"ratio": c["ratio"]["label"], "output_name": c["output_name"],
                 "width": c["width"], "height": c["height"],
                 "source_width": c["source_width"], "source_height": c["source_height"]}
                for c in cells
            ],
            "skipped": skipped,
        }, fh, indent=2)
    lines = [f"skipped {s['ratio']} at {s['output_name']} ({s['width']}x{s['height']}): {s['reason']}" for s in skipped]
    if lines:
        (run_dir / "profile" / "skipped.txt").write_text("\n".join(lines) + "\n")
        for line in lines:
            print(f"note: {line}", flush=True)

    methods = cfg["methods"]
    if cfg["prewarm"]:
        # One discarded warm-up profile to ramp clocks before the paired protocol.
        method = "cross12" if "cross12" in methods else methods[0]
        spec = METHOD_SPECS[method]
        args = [
            "spatial-profile", "-m", spec["cli_method"], "-w", "1920", "-h", "1200",
            "-f", "1.5", "-s", "0", "-u", "12", "-W", "1000", "-n", "8", spec["fp_arg"],
        ]
        if cfg["gpu"]:
            args += ["-g", cfg["gpu"]]
        cmd, display = runner.cli_command(args)
        rc, out, _ = runner.run(
            cmd, display, logs_dir / "prewarm.log",
            env=runner.local_cli_env() if runner.cfg["device_host"] == "local" else None,
        )
        if cfg["device_host"] != "local" and rc == 255:
            raise VerifyError("SSH transport failure during performance prewarm")
        print(f"prewarm exit={rc}", flush=True)

    rows: list[dict] = []
    seq = 0
    for repeat in range(1, cfg["repeats"] + 1):
        cell_offset = (repeat - 1) % len(cells)
        ordered_cells = cells[cell_offset:] + cells[:cell_offset]
        for ci, cell in enumerate(ordered_cells):
            ratio = cell["ratio"]
            method_offset = (repeat - 1 + ci) % len(methods)
            ordered_methods = methods[method_offset:] + methods[:method_offset]
            for method in ordered_methods:
                seq += 1
                spec = METHOD_SPECS[method]
                sharpness = method_sharpness(cfg, method)
                args = [
                    "spatial-profile", "-m", spec["cli_method"],
                    "-w", str(cell["width"]), "-h", str(cell["height"]),
                    "-f", ratio["factor"], "-s", str(sharpness),
                    "-u", str(cfg["warmup_iters"]), "-W", str(cfg["warmup_ms"]),
                    "-n", str(cfg["samples"]), spec["fp_arg"],
                ]
                if cfg["gpu"]:
                    args += ["-g", cfg["gpu"]]
                log_name = (
                    f"r{repeat}-{seq:03d}-{slugify(ratio['label'])}-"
                    f"{slugify(cell['output_name'])}-{slugify(method)}.log"
                )
                log_path = logs_dir / log_name
                cmd, display = runner.cli_command(args)
                print(
                    f"profile repeat {repeat}/{cfg['repeats']} seq {seq}: "
                    f"{ratio['label']} {cell['output_name']} {method}",
                    flush=True,
                )
                rc, out, duration = runner.run(
                    cmd, display, log_path,
                    env=runner.local_cli_env() if cfg["device_host"] == "local" else None,
                )
                if cfg["device_host"] != "local" and rc == 255:
                    raise VerifyError(
                        f"SSH transport failure during performance {ratio['label']} {cell['output_name']} {method}"
                    )
                row = profile_row_from_log(
                    run_dir, cfg, repeat, seq, cell, ratio, method, sharpness,
                    log_path, rc, out, duration,
                )
                csv_append(raw_path, TIMING_FIELDS, row)
                rows.append(row)
                if row["result"] != "PASS":
                    print(
                        f"profile FAIL seq {seq} {ratio['label']} {cell['output_name']} {method}: "
                        f"{row['failure_reason']}",
                        flush=True,
                    )
    return rows


def read_csv(path: Path) -> list[dict]:
    if not path.exists() or path.stat().st_size == 0:
        return []
    with open(path, newline="") as fh:
        return list(csv.DictReader(fh))


def aggregate_profile(runner: Runner, cfg: dict, raw_rows: list[dict]) -> tuple[int, int]:
    """Write timing-summary.csv, paired.csv, paired-summary.csv, ratio-summary.csv."""
    run_dir = runner.run_dir
    profile_dir = run_dir / "profile"
    failures = sum(1 for r in raw_rows if r["result"] != "PASS")
    pass_rows = [r for r in raw_rows if r["result"] == "PASS" and r["median_gpu_us"] != ""]
    ratio_order = {r["label"]: i for i, r in enumerate(cfg["ratios"])}
    size_order = {s["name"]: i for i, s in enumerate(cfg["sizes"])}
    method_order = {m: i for i, m in enumerate(METHOD_SPECS)}
    # Cell ordering follows the configured ratio/size order, not rotated run order.
    cell_seen: dict[tuple[str, str], dict] = {}
    for r in pass_rows:
        key = (r["ratio"], r["output_name"])
        if key not in cell_seen:
            cell_seen[key] = r
    sorted_cells = sorted(
        cell_seen.values(),
        key=lambda r: (ratio_order.get(r["ratio"], 999), size_order.get(r["output_name"], 999)),
    )
    cell_keys = [(r["ratio"], r["output_name"]) for r in sorted_cells]

    grouped: dict[tuple[str, str, str], list[dict]] = {}
    for r in pass_rows:
        try:
            value = float(r["median_gpu_us"])
        except ValueError:
            continue
        grouped.setdefault((r["ratio"], r["output_name"], r["method"]), []).append((value, r))

    summary_rows: list[dict] = []
    for ratio_label, output_name in cell_keys:
        for method in sorted(METHOD_SPECS, key=lambda m: method_order.get(m, 999)):
            group = grouped.get((ratio_label, output_name, method))
            if not group:
                continue
            first = group[0][1]
            values = [v for v, _ in group]
            summary_rows.append({
                "ratio": ratio_label,
                "factor": first["factor"],
                "numerator": first["numerator"],
                "denominator": first["denominator"],
                "output_name": output_name,
                "width": first["width"],
                "height": first["height"],
                "source_width": first["source_width"],
                "source_height": first["source_height"],
                "method": method,
                "cli_method": first["cli_method"],
                "precision": first["precision"],
                "sharpness": first["sharpness"],
                "repeats": len(values),
                "median_gpu_us": f"{statistics.median(values):.3f}",
                "min_gpu_us": f"{min(values):.3f}",
                "max_gpu_us": f"{max(values):.3f}",
                "mean_gpu_us": f"{statistics.fmean(values):.3f}",
                "stdev_gpu_us": f"{statistics.stdev(values):.3f}" if len(values) > 1 else "0.000",
                "presentation_transport": first["presentation_transport"],
                "gpu": first["gpu"],
            })
    csv_write(profile_dir / "timing-summary.csv", SUMMARY_FIELDS, summary_rows)

    pairs = PAIR_COMPARISONS
    by_repeat_cell: dict[tuple[int, str, str], dict[str, float]] = {}
    sharpness_by_repeat_cell: dict[tuple[int, str, str], dict[str, str]] = {}
    meta_by_key: dict[tuple[int, str, str], dict] = {}
    for r in pass_rows:
        try:
            value = float(r["median_gpu_us"])
        except ValueError:
            continue
        key = (int(r["repeat"]), r["ratio"], r["output_name"])
        by_repeat_cell.setdefault(key, {})[r["method"]] = value
        sharpness_by_repeat_cell.setdefault(key, {})[r["method"]] = r["sharpness"]
        meta_by_key.setdefault(key, r)
    pair_rows: list[dict] = []
    for key in sorted(by_repeat_cell, key=lambda k: (k[0], ratio_order.get(k[1], 999), size_order.get(k[2], 999))):
        repeat, ratio_label, output_name = key
        values = by_repeat_cell[key]
        sharpness_values = sharpness_by_repeat_cell[key]
        meta = meta_by_key[key]
        for left, right in pairs:
            if left not in values or right not in values:
                continue
            lv, rv = values[left], values[right]
            pair_rows.append({
                "repeat": repeat, "ratio": ratio_label, "factor": meta["factor"],
                "output_name": output_name, "width": meta["width"], "height": meta["height"],
                "left_method": left, "right_method": right,
                "left_sharpness": sharpness_values.get(left, ""),
                "right_sharpness": sharpness_values.get(right, ""),
                "left_median_gpu_us": f"{lv:.3f}", "right_median_gpu_us": f"{rv:.3f}",
                "delta_us": f"{lv - rv:.3f}",
                "ratio_left_over_right": f"{lv / rv:.4f}" if rv else "",
            })
    pair_fields = [
        "repeat", "ratio", "factor", "output_name", "width", "height", "left_method",
        "right_method", "left_sharpness", "right_sharpness",
        "left_median_gpu_us", "right_median_gpu_us", "delta_us",
        "ratio_left_over_right",
    ]
    csv_write(profile_dir / "paired.csv", pair_fields, pair_rows)

    pair_groups: dict[tuple[str, str, str, str], list[dict]] = {}
    for row in pair_rows:
        key = (row["ratio"], row["output_name"], row["left_method"], row["right_method"])
        pair_groups.setdefault(key, []).append(row)
    pair_summary: list[dict] = []
    for key in sorted(pair_groups, key=lambda k: (
        ratio_order.get(k[0], 999), size_order.get(k[1], 999),
        method_order.get(k[2], 999), method_order.get(k[3], 999),
    )):
        ratio_label, output_name, left, right = key
        grp = pair_groups[key]
        left_vals = [float(r["left_median_gpu_us"]) for r in grp]
        right_vals = [float(r["right_median_gpu_us"]) for r in grp]
        delta_vals = [float(r["delta_us"]) for r in grp]
        ratio_vals = [float(r["ratio_left_over_right"]) for r in grp if r["ratio_left_over_right"]]
        first = grp[0]
        pair_summary.append({
            "ratio": ratio_label,
            "factor": first["factor"],
            "output_name": output_name,
            "width": first["width"],
            "height": first["height"],
            "left_method": left,
            "right_method": right,
            "left_sharpness": first.get("left_sharpness", ""),
            "right_sharpness": first.get("right_sharpness", ""),
            "repeats": len(grp),
            "left_gpu_us_median": f"{statistics.median(left_vals):.3f}",
            "right_gpu_us_median": f"{statistics.median(right_vals):.3f}",
            "delta_us_median": f"{statistics.median(delta_vals):.3f}",
            "ratio_left_over_right_median": f"{statistics.median(ratio_vals):.4f}" if ratio_vals else "",
            "ratio_min": f"{min(ratio_vals):.4f}" if ratio_vals else "",
            "ratio_max": f"{max(ratio_vals):.4f}" if ratio_vals else "",
        })
    csv_write(profile_dir / "paired-summary.csv", PAIR_SUMMARY_FIELDS, pair_summary)

    primary_output = None
    for size in cfg["sizes"]:
        if any(r["output_name"] == size["name"] for r in summary_rows):
            primary_output = size["name"]
            break
    ratio_rows = [r for r in summary_rows if r["output_name"] == primary_output]
    ratio_fields = [
        "ratio", "factor", "output_name", "width", "height", "method", "sharpness", "repeats",
        "median_gpu_us", "min_gpu_us", "max_gpu_us",
    ]
    csv_write(profile_dir / "ratio-summary.csv", ratio_fields, ratio_rows)
    return failures, len(raw_rows)


def cgvqm_env(cfg: dict, iso: Path, ws: Path | None) -> dict:
    env = os.environ.copy()
    env["CGVQM_WORKSPACE"] = str(iso)
    if ws is not None:
        env["CGVQM_VENDOR"] = str(ws / "vendor/CGVQM")
    return env


def write_checks(path: Path, checks: list[dict]) -> None:
    csv_write(path, CGVQM_FIELDS, checks)


def prepare_cgvqm_iso(run_dir: Path, ws: Path) -> Path:
    iso = run_dir / "cgvqm" / "workspace"
    if iso.exists():
        shutil.rmtree(iso)
    (iso / "results").mkdir(parents=True, exist_ok=True)
    for name in ("download", "vendor", "work", "tables"):
        src = ws / name
        if src.exists():
            os.symlink(src.resolve(), iso / name)
    ws_results = ws / "results"
    if ws_results.exists():
        for name in (
        "scores.csv", "analysis.md", "screenshot-rmse.csv", "sanity.txt",
        "sharpness-rmse.json", "sharpness-cgvqm.json",
    ):
            src = ws_results / name
            if src.exists():
                shutil.copy2(src, iso / "results" / name)
        rows_src = ws_results / "rows"
        if rows_src.exists():
            shutil.copytree(rows_src, iso / "results/rows", dirs_exist_ok=True)
    return iso


def compare_json_values(generated, committed, tolerance: float, path: str = "$") -> tuple[bool, str]:
    """Compare deterministic JSON metric trees numerically within tolerance."""
    if isinstance(committed, dict):
        if not isinstance(generated, dict):
            return False, f"{path}: type mismatch"
        if set(generated) != set(committed):
            return False, f"{path}: keys differ generated={sorted(generated)} committed={sorted(committed)}"
        for key in committed:
            ok, detail = compare_json_values(generated[key], committed[key], tolerance, f"{path}.{key}")
            if not ok:
                return ok, detail
        return True, "equal"
    if isinstance(committed, list):
        if not isinstance(generated, list) or len(generated) != len(committed):
            return False, f"{path}: list length mismatch"
        for i, (g, c) in enumerate(zip(generated, committed)):
            ok, detail = compare_json_values(g, c, tolerance, f"{path}[{i}]")
            if not ok:
                return ok, detail
        return True, "equal"
    if isinstance(committed, (int, float)) and not isinstance(committed, bool):
        try:
            diff = abs(float(generated) - float(committed))
        except (TypeError, ValueError):
            return False, f"{path}: non-numeric generated={generated!r}"
        if diff > tolerance:
            return False, f"{path}: {generated} vs {committed} (diff {diff:.6g} > {tolerance:g})"
        return True, "equal"
    if generated != committed:
        return False, f"{path}: {generated!r} vs {committed!r}"
    return True, "equal"


def compare_csv_tables(generated: Path, committed: Path, tolerance: float) -> tuple[bool, str]:
    gen_rows = read_csv(generated)
    ref_rows = read_csv(committed)
    if len(gen_rows) != len(ref_rows):
        return False, f"row count {len(gen_rows)} != committed {len(ref_rows)}"
    if not gen_rows:
        return True, "both empty"
    fields = list(ref_rows[0].keys())
    if list(gen_rows[0].keys()) != fields:
        return False, f"header mismatch: {list(gen_rows[0].keys())} vs {fields}"
    max_diff = 0.0
    first_diff = ""
    for i, (g, r) in enumerate(zip(gen_rows, ref_rows)):
        for field in fields:
            gv, rv = g.get(field, ""), r.get(field, "")
            try:
                diff = abs(float(gv) - float(rv))
                max_diff = max(max_diff, diff)
                if diff > tolerance and not first_diff:
                    first_diff = f"row {i} {field}: {gv} vs {rv} (diff {diff})"
            except ValueError:
                if gv != rv and not first_diff:
                    first_diff = f"row {i} {field}: {gv!r} vs {rv!r}"
    ok = not first_diff
    detail = f"{len(gen_rows)} rows; max numeric abs diff {max_diff:.6g} (tol {tolerance:g})"
    if first_diff:
        detail += f"; first mismatch: {first_diff}"
    return ok, detail


def run_cgvqm(runner: Runner, cfg: dict) -> list[dict]:
    run_dir = runner.run_dir
    cgvqm_run_dir = run_dir / "cgvqm"
    logs_dir = cgvqm_run_dir / "logs"
    logs_dir.mkdir(parents=True, exist_ok=True)
    checks_path = cgvqm_run_dir / "checks.csv"
    checks: list[dict] = []

    def add_check(name: str, status: str, detail: str, log_file: str = "") -> None:
        checks.append({"check": name, "status": status, "detail": detail, "log_file": log_file})
        write_checks(checks_path, checks)
        print(f"cgvqm {name}: {status} - {detail}", flush=True)

    mode = cfg["cgvqm_mode"]
    ws_raw = cfg["cgvqm_workspace"]
    ws = Path(ws_raw).expanduser().resolve() if ws_raw else None
    if mode == "0":
        add_check("cgvqm-workspace", "SKIP", "disabled by BENCH_CGVQM=0")
        return checks
    if ws is None or not ws.is_dir():
        if mode == "1" or cfg["full_cgvqm"]:
            add_check("cgvqm-workspace", "FAIL", f"CGVQM workspace unavailable: {ws_raw or '(unset)'}")
            return checks
        add_check("cgvqm-workspace", "SKIP", f"not found: {ws_raw or '(unset)'}")
        return checks
    for script in ("score.py", "analyze.py"):
        if not (CGVQM_DIR / script).is_file():
            add_check("cgvqm-scripts", "FAIL", f"missing {CGVQM_DIR / script}")
            return checks
    py = cfg["cgvqm_python"]
    if not py or not Path(py).exists():
        if mode == "1" or cfg["full_cgvqm"]:
            add_check("cgvqm-python", "FAIL", f"Python interpreter unavailable: {py}")
            return checks
        add_check("cgvqm-workspace", "SKIP", f"workspace found at {ws} but Python interpreter unavailable")
        return checks
    add_check("cgvqm-workspace", "PASS", f"workspace={ws}; python={py}")

    # Structural check of committed tables (independent of the workspace cache).
    try:
        score_rows = read_csv(COMMITTED_CGVQM / "scores.csv")
        scenes = sorted({r["scene"] for r in score_rows})
        variants = sorted({r["variant"] for r in score_rows})
        shot_rows = read_csv(COMMITTED_CGVQM / "screenshot-rmse.csv")
        sanity_lines = (COMMITTED_CGVQM / "sanity.txt").read_text().strip().splitlines()
        problems = []
        if len(scenes) != 14:
            problems.append(f"expected 14 scenes, found {len(scenes)}")
        if len(variants) != 7:
            problems.append(f"expected 7 variants, found {len(variants)}")
        if len(score_rows) != 98:
            problems.append(f"expected 98 score rows, found {len(score_rows)}")
        if len(shot_rows) != 40:
            problems.append(f"expected 40 screenshot rows, found {len(shot_rows)}")
        if len(sanity_lines) != 2:
            problems.append(f"expected 2 sanity lines, found {len(sanity_lines)}")
        for r in score_rows:
            for f in ("rgb_rmse", "frame_rmse_mean", "cgvqm-2", "cgvqm-2-max", "cgvqm-5", "cgvqm-5-max"):
                if not str(r.get(f, "")).strip():
                    problems.append(f"empty {f} in {r.get('scene')}/{r.get('variant')}")
                    break
        add_check(
            "committed-tables-structure", "PASS" if not problems else "FAIL",
            "; ".join(problems) if problems else
            "14 scenes x 7 variants = 98 complete score rows; 40 screenshot rows; 2 sanity lines",
        )
    except Exception as exc:
        add_check("committed-tables-structure", "FAIL", str(exc))

    iso = prepare_cgvqm_iso(run_dir, ws)
    env = cgvqm_env(cfg, iso, ws)
    env.setdefault("PYTHONUNBUFFERED", "1")

    # Structural check of committed sharpness research tables.
    try:
        rmse_doc = json.loads((COMMITTED_CGVQM / "sharpness-rmse.json").read_text())
        cgvqm_doc = json.loads((COMMITTED_CGVQM / "sharpness-cgvqm.json").read_text())
        problems = []
        rmse_rows = rmse_doc.get("rows", [])
        rmse_mean = rmse_doc.get("mean", {})
        if len(rmse_rows) != 14:
            problems.append(f"expected 14 RGB RMSE sweep scenes, found {len(rmse_rows)}")
        required_levels = [float(lv) for lv in SHARPNESS_LEVELS]
        mean_levels = {round(float(k), 4) for k in rmse_mean}
        missing_rmse = [lv for lv in required_levels if lv not in mean_levels]
        if missing_rmse:
            problems.append(f"missing RMSE sweep levels {missing_rmse}")
        if len(cgvqm_doc) != 4:
            problems.append(f"expected 4 CGVQM sharpness scenes, found {len(cgvqm_doc)}")
        for entry in cgvqm_doc:
            levels = [round(float(x), 4) for x in entry.get("levels", [])]
            if levels != required_levels:
                problems.append(f"{entry.get('scene')}: levels {levels} != {required_levels}")
            variants = entry.get("variants", [])
            if len(variants) != len(SHARPNESS_LEVELS):
                problems.append(f"{entry.get('scene')}: {len(variants)} variants")
            for variant in variants:
                for field in ("rgb_rmse", "cgvqm-2", "cgvqm-5"):
                    if field not in variant:
                        problems.append(f"{entry.get('scene')} s={variant.get('level')}: missing {field}")
        add_check(
            "committed-sharpness-structure", "PASS" if not problems else "FAIL",
            "; ".join(problems) if problems else
            "14-scene RGB sweep with 11 levels; 4-scene CGVQM sharpness sweep at 0/0.1/0.2/0.4/0.8",
        )
    except Exception as exc:
        add_check("committed-sharpness-structure", "FAIL", str(exc))

    # 1. Validate cached-reference arithmetic against CGVQM.feature_diff.
    log = logs_dir / "score-validate-only.log"
    cmd = [py, str(CGVQM_DIR / "score.py"), "--validate-only"]
    rc, out, _ = runner.run(cmd, shlex.join(cmd), log, env=env)
    ok = rc == 0 and "alignment cgvqm-2:" in out and "alignment cgvqm-5:" in out
    detail = "matches CGVQM.feature_diff" if ok else f"exit={rc}; missing alignment output"
    add_check("score.py --validate-only", "PASS" if ok else "FAIL", detail, str(log.relative_to(run_dir)))

    # 2. Reference-vs-reference sanity check using the same model arithmetic.
    sanity_code = r"""
import os, sys, torch
repo_cgvqm = os.environ["CGVQM_BENCH_CGVQM_DIR"]
sys.path.insert(0, repo_cgvqm)
sys.path.insert(0, os.path.join(os.environ["CGVQM_WORKSPACE"], "vendor", "CGVQM"))
import score
for kind in score.METRICS:
    model = score.load_model(kind)
    weights = torch.split(model.feature_weights.abs(), model.chns, dim=1)
    torch.manual_seed(0)
    x = torch.randn(1, 3, 6, 64, 64)
    with torch.no_grad():
        rl = score.levels_of(model, x)
        q, em = score.score_patch(model, rl, x, x.shape[2:], weights, model.alpha)
    qv = 100.0 - float(q[0])
    max_abs = float(em.abs().max())
    print(f"{kind} ref-vs-ref: q={qv:.4f} max_abs_emap={max_abs:.0f}")
    if abs(qv - 100.0) > 1e-4 or max_abs != 0.0:
        raise SystemExit(1)
"""
    env2 = env.copy()
    env2["CGVQM_BENCH_CGVQM_DIR"] = str(CGVQM_DIR)
    log = logs_dir / "ref-vs-ref.log"
    cmd = [py, "-c", sanity_code]
    rc, out, _ = runner.run(cmd, f"{py} -c '<ref-vs-ref sanity>'", log, env=env2)
    generated = [line.strip() for line in out.splitlines() if "ref-vs-ref:" in line]
    expected = [line.strip() for line in (COMMITTED_CGVQM / "sanity.txt").read_text().splitlines() if line.strip()]
    ok = rc == 0 and generated == expected
    detail = (
        "generated sanity matches results/spatial/cgvqm/sanity.txt"
        if ok else f"exit={rc}; generated={generated} expected={expected}"
    )
    add_check("reference-vs-reference sanity", "PASS" if ok else "FAIL", detail, str(log.relative_to(run_dir)))

    # 3. Full or cached score table reproduction.
    if cfg["full_cgvqm"]:
        args = [
            py, str(CGVQM_DIR / "score.py"), "--force",
            "--workers", str(cfg["cgvqm_workers"]),
            "--threads", str(cfg["cgvqm_threads"]),
            "--batch", str(cfg["cgvqm_batch"]),
        ]
        log = logs_dir / "score-full-14-scenes.log"
        print("Running FULL 14-scene CGVQM rescoring (expected 1-2 hours on CPU)...", flush=True)
        rc, out, _ = runner.run(args, shlex.join(args), log, env=env)
        ok_score, score_detail = compare_csv_tables(
            iso / "results/scores.csv", COMMITTED_CGVQM / "scores.csv", cfg["cgvqm_tolerance"]
        )
        add_check(
            "full-14-scene-rescoring", "PASS" if rc == 0 and ok_score else "FAIL",
            f"exit={rc}; {score_detail}", str(log.relative_to(run_dir)),
        )
    else:
        rows_dir = iso / "results/rows"
        rows_files = list(rows_dir.glob("*.csv")) if rows_dir.exists() else []
        if len(rows_files) == 14:
            args = [py, str(CGVQM_DIR / "score.py")]
            log = logs_dir / "score-cached-regenerate.log"
            rc, out, _ = runner.run(args, shlex.join(args), log, env=env)
            ok_scores, detail_scores = compare_csv_tables(
                iso / "results/scores.csv", COMMITTED_CGVQM / "scores.csv", 0.0
            )
            add_check(
                "cached scores.csv regeneration", "PASS" if rc == 0 and ok_scores else "FAIL",
                f"exit={rc}; {detail_scores}", str(log.relative_to(run_dir)),
            )
        else:
            add_check(
                "cached scores.csv regeneration", "SKIP",
                f"workspace results/rows has {len(rows_files)} scene files, need 14",
            )
        add_check(
            "full-14-scene-rescoring", "SKIP",
            "NOT RUN by default; use --full-cgvqm for the 1-2 hour 14-scene CPU replay",
        )

    # 4. Report regeneration with analyze.py.
    log = logs_dir / "analyze.log"
    args = [py, str(CGVQM_DIR / "analyze.py")]
    rc, out, _ = runner.run(args, shlex.join(args), log, env=env)
    gen_analysis = iso / "results/analysis.md"
    ref_analysis = COMMITTED_CGVQM / "analysis.md"
    if rc == 0 and gen_analysis.exists():
        identical = gen_analysis.read_bytes() == ref_analysis.read_bytes()
        if identical:
            detail = "analysis.md byte-identical to committed results/spatial/cgvqm/analysis.md"
        else:
            detail = "analysis.md differs from committed results/spatial/cgvqm/analysis.md"
        add_check(
            "analyze.py report", "PASS" if identical else "FAIL",
            detail, str(log.relative_to(run_dir)),
        )
    else:
        add_check(
            "analyze.py report", "FAIL",
            f"exit={rc}; generated analysis exists={gen_analysis.exists()}",
            str(log.relative_to(run_dir)),
        )

    # 5. Optional bounded one-scene forced rescoring (minutes; opt-in).
    if cfg["cgvqm_scene"]:
        scene = cfg["cgvqm_scene"]
        args = [
            py, str(CGVQM_DIR / "score.py"), "--scenes", scene, "--force",
            "--workers", "1", "--threads", str(cfg["cgvqm_threads"]),
            "--batch", str(cfg["cgvqm_batch"]),
        ]
        log = logs_dir / f"score-bounded-{slugify(scene)}.log"
        print(f"Running bounded forced CGVQM rescoring for scene {scene}...", flush=True)
        rc, out, _ = runner.run(args, shlex.join(args), log, env=env)
        gen_rows = iso / f"results/rows/{scene}.csv"
        committed_rows = COMMITTED_CGVQM / "scores.csv"
        if rc == 0 and gen_rows.exists():
            gen = read_csv(gen_rows)
            ref = [r for r in read_csv(committed_rows) if r["scene"] == scene]
            ok_b, detail_b = compare_rows(gen, ref, cfg["cgvqm_tolerance"])
        else:
            ok_b, detail_b = False, f"exit={rc}; generated rows exists={gen_rows.exists()}"
        add_check(
            f"bounded-scene:{scene}", "PASS" if ok_b else "FAIL",
            detail_b, str(log.relative_to(run_dir)),
        )
    else:
        add_check(
            "bounded-scene-rescoring", "SKIP",
            "NOT RUN; set BENCH_CGVQM_SCENE=<scene> for one forced scene (minutes on CPU)",
        )
    # 6. Optional current-table sharpness replay (RGB sweep + 4-scene CGVQM).
    if cfg.get("sharpness_cgvqm"):
        rmse_out = iso / "results/sharpness-rmse.generated.json"
        args = [
            py, str(CGVQM_DIR / "sharp_sweep.py"), "--frames", "5",
            "--out", str(rmse_out),
        ]
        log = logs_dir / "sharpness-rmse.log"
        print("Running sharpness RGB RMSE sweep (14 scenes, 5 frames)...", flush=True)
        rc, out, _ = runner.run(args, shlex.join(args), log, env=env)
        if rc == 0 and rmse_out.exists():
            gen_doc = json.loads(rmse_out.read_text())
            ref_doc = json.loads((COMMITTED_CGVQM / "sharpness-rmse.json").read_text())
            ok_r, detail_r = compare_json_values(gen_doc, ref_doc, 1e-4)
            detail_r = f"exit={rc}; generated matches sharpness-rmse.json ({detail_r})" if ok_r else f"exit={rc}; {detail_r}"
        else:
            ok_r, detail_r = False, f"exit={rc}; generated exists={rmse_out.exists()}"
        add_check(
            "sharpness-rgb-sweep", "PASS" if ok_r else "FAIL",
            detail_r, str(log.relative_to(run_dir)),
        )

        cgvqm_out = iso / "results/sharpness-cgvqm.generated.json"
        args = [
            py, str(CGVQM_DIR / "score_sharpness.py"),
            "--scenes", "Bistro", "Bridge", "Clothes", "Street",
            "--frames", "30", "--levels", *SHARPNESS_LEVELS,
            "--workers", str(cfg["cgvqm_workers"]),
            "--threads", str(cfg["cgvqm_threads"]),
            "--out", str(cgvqm_out),
        ]
        log = logs_dir / "sharpness-cgvqm.log"
        print("Running sharpness CGVQM-2/CGVQM-5 replay (4 scenes)...", flush=True)
        rc, out, _ = runner.run(args, shlex.join(args), log, env=env)
        if rc == 0 and cgvqm_out.exists():
            gen_doc = json.loads(cgvqm_out.read_text())
            ref_doc = json.loads((COMMITTED_CGVQM / "sharpness-cgvqm.json").read_text())
            ok_c, detail_c = compare_json_values(gen_doc, ref_doc, cfg["cgvqm_tolerance"])
            detail_c = f"exit={rc}; generated matches sharpness-cgvqm.json ({detail_c})" if ok_c else f"exit={rc}; {detail_c}"
        else:
            ok_c, detail_c = False, f"exit={rc}; generated exists={cgvqm_out.exists()}"
        add_check(
            "sharpness-cgvqm", "PASS" if ok_c else "FAIL",
            detail_c, str(log.relative_to(run_dir)),
        )
    else:
        add_check(
            "sharpness-cgvqm", "SKIP",
            "NOT RUN; use --sharpness-cgvqm for the ~10-20 minute CPU replay of the exact 1.5x sharpness model",
        )

    # The isolated workspace only holds symlinks and copied/generated tables; keep
    # logs and parsed check results in the run directory, not transient symlinks.
    if not any(c["status"] == "FAIL" for c in checks):
        shutil.rmtree(iso, ignore_errors=True)
    return checks


def compare_rows(gen_rows: list[dict], ref_rows: list[dict], tolerance: float) -> tuple[bool, str]:
    if len(gen_rows) != len(ref_rows):
        return False, f"row count {len(gen_rows)} != committed {len(ref_rows)}"
    if not gen_rows:
        return True, "both empty"
    fields = list(ref_rows[0].keys())
    max_diff = 0.0
    first_mismatch = ""
    for i, (g, r) in enumerate(zip(gen_rows, ref_rows)):
        for field in fields:
            gv, rv = g.get(field, ""), r.get(field, "")
            try:
                diff = abs(float(gv) - float(rv))
                max_diff = max(max_diff, diff)
                if diff > tolerance and not first_mismatch:
                    first_mismatch = f"row {i} {field}: {gv} vs {rv} (diff {diff})"
            except ValueError:
                if gv != rv and not first_mismatch:
                    first_mismatch = f"row {i} {field}: {gv!r} vs {rv!r}"
    detail = f"{len(gen_rows)} rows; max abs diff {max_diff:.6g} (tol {tolerance:g})"
    if first_mismatch:
        detail += f"; first mismatch: {first_mismatch}"
    return not first_mismatch, detail


def build_summary(run_dir: Path, meta: dict, cfg: dict) -> str:
    lines: list[str] = []
    exit_code = meta.get("exit_code", 1)
    overall = "PASS" if exit_code == 0 else "FAIL"
    mode = meta.get("execution_mode", cfg.get("device_host", ""))
    lines.append(f"# Spatial scaling verification run `{cfg['run_id']}`\n")
    lines.append(f"- **Overall: {overall}** (exit code {exit_code})")
    if mode == "local":
        lines.append(
            "- **Scope: LOCAL OVERRIDE — this was NOT a device run over SSH.** "
            "Performance numbers in this run are only local GPU/Lavapipe measurements "
            "for protocol/parser validation unless the local device is the target GPU."
        )
    else:
        lines.append(f"- **Scope: SSH device run on `{cfg['device_host']}`**")
    lines.append(f"- Started: {meta.get('started_utc', '')}")
    lines.append(f"- Ended: {meta.get('ended_utc', '')}")
    lines.append(f"- Duration: {meta.get('duration_seconds', 0):.1f} s")
    lines.append(f"- Repo commit: `{meta.get('repo_git_commit', 'unknown')}`")
    lines.append(f"- MAKO CLI: `{cfg.get('mako_cli', '')}`")
    lines.append(f"  - local SHA-256: `{meta.get('cli_sha256', '')}`")
    lines.append(f"  - MAKO source commit: `{meta.get('mako_git_commit', 'unknown')}`")
    if mode != "local":
        lines.append(f"  - remote copied path: `{cfg.get('remote_bin', '')}` (fresh copy verified SHA-256 `{meta.get('remote_sha256', '')}`)")
    if meta.get("error"):
        lines.append(f"- **Error:** {meta['error']}")
    lines.append("")

    lines.append("## Environment and logs\n")
    lines.append(f"- Master run log: `{run_dir / 'run.log'}`")
    lines.append(f"- Commands and exit codes: `{run_dir / 'logs/commands.log'}`")
    lines.append(f"- Environment details: `{run_dir / 'environment.txt'}`")
    lines.append(f"- Device probe: `{run_dir / 'logs/device-info.log'}`")
    lines.append(f"- Raw quality logs: `{run_dir / 'quality/logs'}`")
    lines.append(f"- Raw profile logs: `{run_dir / 'profile/logs'}`")
    lines.append(f"- CGVQM logs: `{run_dir / 'cgvqm/logs'}`")
    if (run_dir / "environment.txt").exists():
        lines.append("\n```text")
        lines.extend((run_dir / "environment.txt").read_text().rstrip().splitlines())
        lines.append("```")
    lines.append("")

    # Quality
    lines.append("## Quality: production `spatial-quality-regression`\n")
    quality_rows = read_csv(run_dir / "quality/quality.csv")
    if quality_rows:
        lines.append(
            "| Ratio | Method | Sharpness | Extent | Result | Mean abs err | Focus err | Severe focus frac | Fine-detail err | Log |"
        )
        lines.append("| --- | --- | ---: | --- | --- | ---: | ---: | ---: | ---: | --- |")
        for r in quality_rows:
            extent = f"{r['source_width']}x{r['source_height']} -> {r['output_width']}x{r['output_height']}"
            lines.append(
                f"| {r['ratio']} | {r['method']} | {r['sharpness']} | {extent} | **{r['result']}** | "
                f"{r['mean_absolute_error']} | {r['focus_region_error']} | "
                f"{r['severe_focus_error_fraction']} | {r['fine_detail_error']} | `{r['log_file']}` |"
            )
        failures = [r for r in quality_rows if r["result"] != "PASS"]
        if failures:
            lines.append("\nQuality failure details:")
            for r in failures:
                lines.append(f"- {r['ratio']} {r['method']}: {r['failure_reason']}")
        else:
            lines.append("\nAll quality cases PASS.")
    else:
        lines.append("_No quality rows recorded (see logs and error above)._")
    lines.append("")

    # Performance
    lines.append("## Performance: `spatial-profile`\n")
    lines.append(
        f"Protocol: interleaved paired repeats (`BENCH_REPEATS={cfg['repeats']}`), "
        f"base sharpness `{cfg['sharpness']}`, Cross12 sharpened methods `{cfg['sharp_level']}`, "
        f"MAKO default-sharpness methods `{cfg['mako_sharp_level']}`, "
        f"`-u {cfg['warmup_iters']} -W {cfg['warmup_ms']} -n {cfg['samples']}`; "
        "methods cycled in rotated order within each cell and cell order rotated per repeat. "
        "Default path is copy-private-output (no direct presentation output), offscreen graph timing only."
    )
    timing_summary = read_csv(run_dir / "profile/timing-summary.csv")
    pair_summary = read_csv(run_dir / "profile/paired-summary.csv")
    ratio_summary = read_csv(run_dir / "profile/ratio-summary.csv")
    raw_timings = read_csv(run_dir / "profile/timings.csv")
    if raw_timings:
        gpu_names = sorted({r.get("gpu", "") for r in raw_timings if r.get("gpu")})
        transports = sorted({r.get("presentation_transport", "") for r in raw_timings if r.get("presentation_transport")})
        bad = [r for r in raw_timings if r["result"] != "PASS"]
        lines.append(
            f"\n- Invocations: {len(raw_timings)}; failures: {len(bad)}; "
            f"GPU: {', '.join(gpu_names) or 'unknown'}; transport: {', '.join(transports) or 'unknown'}"
        )
        if bad:
            lines.append(f"- {len(bad)} profile invocation(s) FAILED; see `profile/timings.csv` and raw logs.")
            for r in bad[:10]:
                lines.append(
                    f"  - repeat {r['repeat']} {r['ratio']} {r['output_name']} {r['method']}: {r['failure_reason']}"
                )
        if ratio_summary:
            primary = ratio_summary[0]["output_name"]
            lines.append(f"\n### Ratio medians at primary `{primary}` output\n")
            lines.append("| Ratio | Factor | Output | Method | Sharpness | Repeats | Median GPU µs | Min µs | Max µs |")
            lines.append("| --- | ---: | --- | --- | ---: | ---: | ---: | ---: | ---: |")
            for r in ratio_summary:
                lines.append(
                    f"| {r['ratio']} | {r['factor']} | {r['width']}x{r['height']} | {r['method']} | "
                    f"{r.get('sharpness', '')} | {r['repeats']} | **{r['median_gpu_us']}** | "
                    f"{r['min_gpu_us']} | {r['max_gpu_us']} |"
                )
        if timing_summary:
            lines.append("\n### All exact ratio/resolution medians\n")
            methods_seen = []
            method_labels: dict[str, str] = {}
            for r in timing_summary:
                if r["method"] not in methods_seen:
                    methods_seen.append(r["method"])
                    method_labels[r["method"]] = f"{r['method']} (s={r.get('sharpness', '')})"
            lines.append(
                "| Ratio | Output | Source -> Output | " + " | ".join(f"{method_labels[m]} µs" for m in methods_seen) + " |"
            )
            lines.append("| --- | --- | --- | " + " | ".join("---:" for _ in methods_seen) + " |")
            cells: list[tuple[str, str, str, dict[str, str]]] = []
            cell_map: dict[tuple[str, str], dict] = {}
            for r in timing_summary:
                key = (r["ratio"], r["output_name"])
                if key not in cell_map:
                    cell_map[key] = {}
                    cells.append((r["ratio"], r["output_name"],
                                  f"{r['source_width']}x{r['source_height']} -> {r['width']}x{r['height']}",
                                  cell_map[key]))
                cell_map[key][r["method"]] = r["median_gpu_us"]
            for ratio_label, output_name, extent, vals in cells:
                lines.append(
                    f"| {ratio_label} | {output_name} | {extent} | " +
                    " | ".join(vals.get(m, "—") for m in methods_seen) + " |"
                )
        if pair_summary:
            primary = ratio_summary[0]["output_name"] if ratio_summary else None
            shown = [r for r in pair_summary if r["output_name"] == primary] if primary else pair_summary
            lines.append(f"\n### Paired comparisons at primary `{primary}` output\n")
            lines.append(
                "| Ratio | Left | Right | Left µs | Right µs | Left−Right µs | Left/Right |"
            )
            lines.append("| --- | --- | --- | ---: | ---: | ---: | ---: |")
            for r in shown:
                lines.append(
                    f"| {r['ratio']} | {r['left_method']} | {r['right_method']} | "
                    f"{r['left_gpu_us_median']} | {r['right_gpu_us_median']} | "
                    f"{r['delta_us_median']} | {r['ratio_left_over_right_median']} "
                    f"[{r['ratio_min']}, {r['ratio_max']}] |"
                )
        lines.append(
            "\nFull tables: `profile/timings.csv` (per invocation), `profile/timing-summary.csv`, "
            "`profile/paired.csv`, `profile/paired-summary.csv`, `profile/ratio-summary.csv`."
        )
        if (run_dir / "profile/skipped.txt").exists():
            lines.append("\nRatio/resolution pairs skipped because they are not exact ratios:")
            lines.extend(f"- {ln}" for ln in (run_dir / "profile/skipped.txt").read_text().strip().splitlines())
    else:
        lines.append("\n_No performance rows recorded (see logs and error above)._")
    lines.append("")

    # CGVQM
    lines.append("## CGVQM / report reproducibility\n")
    checks = read_csv(run_dir / "cgvqm/checks.csv")
    if checks:
        lines.append("| Check | Status | Detail | Log |")
        lines.append("| --- | --- | --- | --- |")
        for r in checks:
            detail = str(r.get("detail", "")).replace("|", "\\|")
            lines.append(
                f"| {r['check']} | **{r['status']}** | {detail} | "
                f"{('`' + r['log_file'] + '`') if r.get('log_file') else ''} |"
            )
    else:
        lines.append("_No CGVQM checks recorded._")
    lines.append("")

    # Tested vs not tested
    lines.append("## What was tested vs not tested\n")
    if mode == "local":
        lines.append(
            "- **Tested (local override):** quality/profile protocol and parsing with the local CLI; "
            "this does not substitute for the Ayaneo 2 SSH device verification."
        )
        lines.append(
            "- **NOT tested here:** Radeon 680M device performance, fresh binary copy to the Ayaneo 2, "
            "device clock/battery state, or device-resident quality runs."
        )
    else:
        lines.append(
            "- **Tested on device:** fresh production CLI copy, quality across selected exact ratios/methods, "
            "and interleaved paired offscreen GPU profile timings."
        )
    lines.append(
        "- **Performance scope:** offscreen copy-private-output graph invocation only; no game rendering, "
        "frame generation, direct presentation path, or display presentation. GPU clock/thermal state is not "
        "controlled; battery/power probe in `logs/device-info.log` records the observed state."
    )
    if cfg.get("full_cgvqm"):
        lines.append("- **CGVQM:** full 14-scene forced rescoring was requested; see checks table for outcome.")
    else:
        lines.append(
            "- **CGVQM:** `score.py --validate-only`, reference-vs-reference sanity, cached "
            "`scores.csv` regeneration, and `analyze.py` report diff were checked. "
            "**Full 14-scene rescoring was NOT run** (use `--full-cgvqm`; documented 1–2 hour CPU replay)."
        )
    if cfg.get("sharpness_cgvqm"):
        lines.append(
            "- **Sharpness CGVQM:** exact 1.5x RGB sweep and 4-scene CGVQM-2/5 replay were requested; "
            "see checks table for outcome."
        )
    else:
        lines.append(
            "- **Sharpness CGVQM:** committed sharpness result structure was checked. The exact 1.5x RGB sweep "
            "and 4-scene CGVQM replay were NOT run (use `--sharpness-cgvqm`; ~10–20 min CPU)."
        )
    lines.append(
        "- **CGVQM bounded one-scene and screenshot RMSE reruns:** not run unless explicitly requested "
        "(`BENCH_CGVQM_SCENE` / `--full-cgvqm`); screenshot reruns also require stream-hook binaries."
    )
    lines.append(
        "- **Ayaneo 2 device verification:** " +
        ("RUN" if mode == "ssh" else "NOT RUN (local override; SSH device was not used)")
    )
    lines.append("")
    return "\n".join(lines) + "\n"


def build_config(full_cgvqm: bool, sharpness_cgvqm: bool = False) -> dict:
    output_dir_raw = os.environ.get("BENCH_OUTPUT_DIR", "results/spatial/benchmarks")
    output_dir = Path(output_dir_raw).expanduser()
    if not output_dir.is_absolute():
        output_dir = ROOT / output_dir
    run_id = os.environ.get("BENCH_RUN_ID") or datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    ratios_raw = os.environ.get("BENCH_RATIOS", "1.5 2 1.3333333 1.25 1.2")
    sizes_raw = os.environ.get("BENCH_SIZES", "1200p 1080p 1440p 4K")
    methods_raw = os.environ.get(
        "BENCH_METHODS",
        "cross12 cross12-fp16 cross12-smaa cross12-smaa-fp16 "
        "cross12-sharp cross12-sharp-fp16 cross12-sharp-smaa cross12-sharp-smaa-fp16 "
        "mako-fp32 mako-fp16 mako-s08-fp32 mako-s08-fp16",
    )
    quality_methods_raw = os.environ.get(
        "BENCH_QUALITY_METHODS", "cross12 cross12-fp16 cross12-smaa cross12-smaa-fp16"
    )
    ratios = [parse_ratio(t) for t in split_list(ratios_raw)]
    sizes = [parse_size(t) for t in split_list(sizes_raw)]
    methods = split_list(methods_raw)
    quality_methods = split_list(quality_methods_raw)
    for name in methods:
        if name not in METHOD_SPECS:
            raise VerifyError(f"unsupported BENCH_METHODS entry {name!r}; choose from {', '.join(METHOD_SPECS)}")
    for name in quality_methods:
        if name not in METHOD_SPECS:
            raise VerifyError(f"unsupported BENCH_QUALITY_METHODS entry {name!r}; choose from {', '.join(METHOD_SPECS)}")
    if not ratios:
        raise VerifyError("BENCH_RATIOS selected no ratios")
    if not sizes:
        raise VerifyError("BENCH_SIZES selected no sizes")
    if not methods:
        raise VerifyError("BENCH_METHODS selected no methods")
    if not quality_methods:
        raise VerifyError("BENCH_QUALITY_METHODS selected no methods")
    quality_sharpness_raw = os.environ.get("BENCH_QUALITY_SHARPNESS", "0 0.2 0.8")
    quality_sharpness_levels = split_list(quality_sharpness_raw)
    if not quality_sharpness_levels:
        raise VerifyError("BENCH_QUALITY_SHARPNESS selected no sharpness levels")
    for level in quality_sharpness_levels:
        try:
            value = float(level)
        except ValueError as exc:
            raise VerifyError(f"BENCH_QUALITY_SHARPNESS contains non-numeric level {level!r}") from exc
        if not (0.0 <= value <= 1.0):
            raise VerifyError(f"BENCH_QUALITY_SHARPNESS level {level!r} must be 0..1")
    base_sharpness = os.environ.get("BENCH_SHARPNESS", "0")
    sharp_level = os.environ.get("BENCH_SHARP_LEVEL", "0.2")
    mako_sharp_level = os.environ.get("BENCH_MAKO_SHARP_LEVEL", "0.8")
    for env_name, level in (
        ("BENCH_SHARPNESS", base_sharpness),
        ("BENCH_SHARP_LEVEL", sharp_level),
        ("BENCH_MAKO_SHARP_LEVEL", mako_sharp_level),
    ):
        try:
            value = float(level)
        except ValueError as exc:
            raise VerifyError(f"{env_name} must be numeric: {level!r}") from exc
        if not (0.0 <= value <= 1.0):
            raise VerifyError(f"{env_name} must be 0..1: {level!r}")
    repeats = int(os.environ.get("BENCH_REPEATS", "3"))
    samples = int(os.environ.get("BENCH_SAMPLES", "48"))
    warmup_ms = int(os.environ.get("BENCH_WARMUP_MS", "500"))
    warmup_iters = int(os.environ.get("BENCH_WARMUP_ITERS", "12"))
    if repeats < 1:
        raise VerifyError("BENCH_REPEATS must be >= 1")
    if not (1 <= samples <= 1000):
        raise VerifyError("BENCH_SAMPLES must be 1..1000")
    if not (0 <= warmup_ms <= 60000):
        raise VerifyError("BENCH_WARMUP_MS must be 0..60000")
    if not (1 <= warmup_iters <= 1000):
        raise VerifyError("BENCH_WARMUP_ITERS must be 1..1000")

    cgvqm_mode = os.environ.get("BENCH_CGVQM", "auto").strip().lower()
    if cgvqm_mode not in {"auto", "0", "1"}:
        raise VerifyError("BENCH_CGVQM must be auto, 0, or 1")
    ws_raw = os.environ.get("BENCH_CGVQM_WORKSPACE") or os.environ.get("CGVQM_WORKSPACE")
    if not ws_raw:
        default_ws = Path.home() / "dev/cgvqm-eval"
        if default_ws.is_dir():
            ws_raw = str(default_ws)
    cgvqm_python = os.environ.get("BENCH_CGVQM_PYTHON")
    if not cgvqm_python and ws_raw:
        candidate = Path(ws_raw).expanduser() / ".venv/bin/python"
        if candidate.exists():
            cgvqm_python = str(candidate)
    if not cgvqm_python:
        cgvqm_python = shutil.which("python3") or sys.executable

    return {
        "run_id": run_id,
        "output_dir": str(output_dir),
        "ratios": ratios, "ratios_raw": ratios_raw,
        "sizes": sizes, "sizes_raw": sizes_raw,
        "methods": methods, "methods_raw": methods_raw,
        "quality_methods": quality_methods, "quality_methods_raw": quality_methods_raw,
        "repeats": repeats, "samples": samples,
        "warmup_ms": warmup_ms, "warmup_iters": warmup_iters,
        "sharpness": base_sharpness,
        "sharp_level": sharp_level,
        "mako_sharp_level": mako_sharp_level,
        "quality_width": int(os.environ.get("BENCH_QUALITY_WIDTH", "1920")),
        "quality_height": int(os.environ.get("BENCH_QUALITY_HEIGHT", "1200")),
        "quality_sharpness_raw": quality_sharpness_raw,
        "quality_sharpness_levels": quality_sharpness_levels,
        "scene": os.environ.get("BENCH_SCENE", "crowd"),
        "scene_time": os.environ.get("BENCH_SCENE_TIME", "0.5"),
        "gpu": os.environ.get("BENCH_GPU", ""),
        "mako_cli": os.environ.get("MAKO_CLI", str(Path.home() / "dev/MAKO/engine/build/local/mako-cli/mako-cli")),
        "device_host": os.environ.get("BENCH_DEVICE_HOST", "lbosscher@192.168.1.112"),
        "remote_bin": os.environ.get("BENCH_REMOTE_BIN", "mako-spatial-verify/mako-cli"),
        "prewarm": env_bool("BENCH_PREWARM", True),
        "cgvqm_mode": cgvqm_mode,
        "cgvqm_workspace": ws_raw or "",
        "cgvqm_python": cgvqm_python,
        "cgvqm_scene": os.environ.get("BENCH_CGVQM_SCENE", ""),
        "cgvqm_workers": int(os.environ.get("BENCH_CGVQM_WORKERS", "8")),
        "cgvqm_threads": int(os.environ.get("BENCH_CGVQM_THREADS", "4")),
        "cgvqm_batch": int(os.environ.get("BENCH_CGVQM_BATCH", "4")),
        "cgvqm_tolerance": float(os.environ.get("BENCH_CGVQM_TOLERANCE", "0.1")),
        "full_cgvqm": full_cgvqm,
        "sharpness_cgvqm": sharpness_cgvqm,
    }


def print_help() -> None:
    print(
        "Usage: research/spatial/benchmarks/run.sh [--full-cgvqm] [--sharpness-cgvqm]\n\n"
        "Runs Cross12 spatial quality, paired GPU performance profiling, and CGVQM/report\n"
        "reproducibility checks. Defaults to SSH device lbosscher@192.168.1.112; set\n"
        "BENCH_DEVICE_HOST=local for a local GPU/Lavapipe override. See README.md for\n"
        "all BENCH_* environment overrides and output layout.\n\n"
        "  --full-cgvqm        Replay all 14 CGVQM scenes (1-2 h CPU)\n"
        "  --sharpness-cgvqm   Replay Cross12 sharpness RGB sweep and 4-scene CGVQM (~10-20 min CPU)\n"
    )


def main() -> int:
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--full-cgvqm", action="store_true")
    parser.add_argument("--sharpness-cgvqm", action="store_true")
    parser.add_argument("-h", "--help", action="store_true")
    args, unknown = parser.parse_known_args()
    if args.help:
        print_help()
        return 0
    if unknown:
        sys.stderr.write(f"unknown argument(s): {' '.join(unknown)}\n")
        print_help()
        return 2

    try:
        cfg = build_config(args.full_cgvqm, args.sharpness_cgvqm)
    except Exception as exc:
        sys.stderr.write(f"configuration error: {exc}\n")
        return 2

    run_dir = Path(cfg["output_dir"]) / cfg["run_id"]
    if run_dir.exists():
        sys.stderr.write(f"run directory already exists: {run_dir}\nSet BENCH_RUN_ID to a new id.\n")
        return 2
    run_dir.mkdir(parents=True)

    log_file = run_dir / "run.log"
    log_handle = open(log_file, "a", encoding="utf-8")
    orig_stdout, orig_stderr = sys.stdout, sys.stderr
    sys.stdout = Tee(log_handle, orig_stdout)
    sys.stderr = Tee(log_handle, orig_stderr)

    started = time.monotonic()
    meta: dict = {
        "run_id": cfg["run_id"],
        "started_utc": utc_now(),
        "execution_mode": "local" if cfg["device_host"] == "local" else "ssh",
        "exit_code": 1,
        "error": "",
    }
    cfg_snapshot = dict(cfg)
    exit_code = 1
    try:
        print(f"=== Spatial benchmark verification run {cfg['run_id']} ===", flush=True)
        print(f"Run directory: {run_dir}", flush=True)
        runner = Runner(cfg, run_dir)
        prepare_execution(runner, cfg, meta)
        write_environment(runner, cfg, meta)

        quality_rows = run_quality(runner, cfg)
        quality_failures = [r for r in quality_rows if r["result"] != "PASS"]
        print(f"quality cases: {len(quality_rows)}, failures: {len(quality_failures)}", flush=True)

        raw_timings = run_profile(runner, cfg)
        timing_failures, total_timings = aggregate_profile(runner, cfg, raw_timings)
        print(f"profile invocations: {total_timings}, failures: {timing_failures}", flush=True)

        checks = run_cgvqm(runner, cfg)
        cgvqm_failures = [c for c in checks if c["status"] == "FAIL"]
        print(f"cgvqm checks: {len(checks)}, failures: {len(cgvqm_failures)}", flush=True)

        if quality_failures or timing_failures or cgvqm_failures:
            exit_code = 1
            meta["error"] = (
                f"quality_failures={len(quality_failures)}, "
                f"timing_failures={timing_failures}, "
                f"cgvqm_failures={len(cgvqm_failures)}"
            )
        else:
            exit_code = 0
    except VerifyError as exc:
        exit_code = 1
        meta["error"] = str(exc)
        print(f"\nERROR: {exc}", file=sys.stderr, flush=True)
    except KeyboardInterrupt:
        exit_code = 130
        meta["error"] = "interrupted"
        print("\nInterrupted", file=sys.stderr, flush=True)
    except Exception:
        exit_code = 1
        meta["error"] = "unexpected exception:\n" + traceback.format_exc()
        traceback.print_exc()
    finally:
        meta["ended_utc"] = utc_now()
        meta["duration_seconds"] = round(time.monotonic() - started, 3)
        meta["exit_code"] = exit_code
        (run_dir / "exit_code.txt").write_text(f"{exit_code}\n")
        if meta.get("error"):
            (run_dir / "error.txt").write_text(str(meta["error"]) + "\n")
        (run_dir / "meta.json").write_text(json.dumps(meta, indent=2, sort_keys=True) + "\n")
        try:
            summary = build_summary(run_dir, meta, cfg_snapshot)
            (run_dir / "summary.md").write_text(summary)
            print(f"\nSummary: {run_dir / 'summary.md'}", flush=True)
            print(f"Run status: {'PASS' if exit_code == 0 else 'FAIL'}"
                  + (" (local override; not an SSH device run)" if cfg_snapshot["device_host"] == "local" else ""),
                  flush=True)
        except Exception:
            traceback.print_exc()
            if exit_code == 0:
                exit_code = 1
        sys.stdout.flush()
        sys.stderr.flush()
        sys.stdout, sys.stderr = orig_stdout, orig_stderr
        log_handle.close()
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
