#!/usr/bin/env python3
"""TradingAgents-AShare 部署脚本 —— 新主服务器 120.26.42.137（Docker 版）

旧机 119.23.155.192 已冻结不再更新（见 deploy.py 已过时），本脚本只往新机部署。

用法:
  python deploy_new.py                 # 自动检测变更（前端/后端/依赖）并部署
  python deploy_new.py --frontend      # 只部署前端（build + 上传 dist）
  python deploy_new.py --backend       # 只部署后端代码（tar api/tradingagents/scheduler + 重启）
  python deploy_new.py --deps          # 只重建镜像（上传 Dockerfile + requirements.lock.txt + docker build）
  python deploy_new.py --dry-run       # 只看会做什么，不上传/不重启

注意:
  - 后端部署是「本地代码覆盖服务器」（tar 覆盖 api/tradingagents/scheduler 三个目录），
    不做 git reset。本地仓库 = 唯一代码源，部署前请确保所有想要的改动都在本地。
  - 依赖变更需同时改 docker/requirements.lock.txt（锁定版本），否则 --deps 不会生效。
"""

import json
import os
import socket
import subprocess
import sys
import tarfile
import tempfile
import time
import urllib.request

import paramiko

# ---------- 配置（新主服务器） ----------
# 凭据不在代码里明文，优先读环境变量，其次读 gitignore 的 deploy/deploy.env
_ENV_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "deploy", "deploy.env")
if os.path.exists(_ENV_FILE):
    with open(_ENV_FILE) as _f:
        for _line in _f:
            _line = _line.strip()
            if _line and not _line.startswith("#") and "=" in _line:
                _k, _, _v = _line.partition("=")
                os.environ.setdefault(_k.strip(), _v.strip())

SERVER = os.environ.get("DEPLOY_SERVER", "")
USER = os.environ.get("DEPLOY_USER", "root")
PASSWORD = os.environ.get("DEPLOY_PASSWORD", "")
REMOTE_DIR = "/opt/tradingagents"
BACKEND_DIRS = ["api", "tradingagents", "scheduler"]
DEP_FILES = {"requirements.txt", "pyproject.toml",
             "docker/requirements.lock.txt", "docker/Dockerfile"}

SSH_CONNECT_TIMEOUT = 30
SSH_CMD_TIMEOUT = 120
SSH_BUILD_TIMEOUT = 1800   # docker build（pip 装依赖）可能较慢
SSH_SFTP_TIMEOUT = 300

PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))
STATE_FILE = os.path.join(PROJECT_DIR, ".deploy_state_new.json")


def load_state():
    if os.path.exists(STATE_FILE):
        with open(STATE_FILE) as f:
            return json.load(f)
    return {"last_commit": None}


def save_state(state):
    with open(STATE_FILE, "w") as f:
        json.dump(state, f, indent=2)


def run_remote(ssh, cmd, timeout=SSH_CMD_TIMEOUT):
    stdin, stdout, stderr = ssh.exec_command(cmd, timeout=timeout)
    return stdout.read().decode(), stderr.read().decode()


def git_changed(last_commit):
    """对比 last_commit..HEAD，判断前端/后端/依赖是否有变更（并列出后端变更文件）"""
    if not last_commit:
        return {"frontend": True, "backend": True, "deps": True, "files": []}
    r = subprocess.run(
        f"git diff --name-only {last_commit} HEAD",
        capture_output=True, shell=True, cwd=PROJECT_DIR, text=True,
    )
    if r.returncode != 0:
        return {"frontend": True, "backend": True, "deps": True, "files": []}
    files = [f for f in r.stdout.strip().split("\n") if f]
    changed = {"frontend": False, "backend": False, "deps": False, "files": files}
    for f in files:
        if f.startswith("frontend/"):
            changed["frontend"] = True
        elif any(f.startswith(d + "/") for d in BACKEND_DIRS):
            changed["backend"] = True
        if f in DEP_FILES:
            changed["deps"] = True
    return changed


# ---------- 前端 ----------
def build_frontend():
    frontend_dir = os.path.join(PROJECT_DIR, "frontend")
    dist_dir = os.path.join(frontend_dir, "dist")
    if os.path.exists(dist_dir):
        subprocess.run(f"rm -rf {dist_dir}", shell=True, cwd=frontend_dir)
    r = subprocess.run("npm run build", cwd=frontend_dir,
                       capture_output=True, shell=True)
    if r.returncode != 0:
        print("[FAIL] 前端构建失败\n" + r.stderr.decode()[-500:])
        sys.exit(1)


def upload_frontend(ssh):
    dist_dir = os.path.join(PROJECT_DIR, "frontend", "dist")
    tmp = tempfile.NamedTemporaryFile(suffix=".tar.gz", delete=False)
    tmp_path = tmp.name
    try:
        with tarfile.open(fileobj=tmp, mode="w:gz") as tar:
            tar.add(dist_dir, arcname="dist")
        tmp.close()
        remote_tar = "/tmp/deploy_frontend.tar.gz"
        sftp = ssh.open_sftp()
        sftp.get_channel().settimeout(SSH_SFTP_TIMEOUT)
        sftp.put(tmp_path, remote_tar)
        sftp.close()
        out, err = run_remote(ssh,
            f"cd {REMOTE_DIR} && rm -rf frontend/dist && "
            f"tar -xzf {remote_tar} -C frontend && rm {remote_tar} && echo OK")
        if "OK" not in out:
            print(f"  [FAIL] 前端解压失败\n{out}\n{err}")
            sys.exit(1)
        print("  [OK] 前端已上传")
    finally:
        if os.path.exists(tmp_path):
            os.unlink(tmp_path)


# ---------- 后端（本地代码 tar 覆盖，非 git reset） ----------
def upload_backend(ssh):
    tmp_path = os.path.join(tempfile.gettempdir(), "deploy_backend.tar")
    try:
        with tarfile.open(tmp_path, "w") as tar:
            for d in BACKEND_DIRS:
                if os.path.isdir(os.path.join(PROJECT_DIR, d)):
                    for root, dirs, files in os.walk(os.path.join(PROJECT_DIR, d)):
                        dirs[:] = [x for x in dirs if x not in ("__pycache__", "data_cache")]
                        for fn in files:
                            if fn.endswith(".pyc"):
                                continue
                            full = os.path.join(root, fn)
                            tar.add(full, arcname=os.path.relpath(full, PROJECT_DIR))
        remote_tar = "/tmp/deploy_backend.tar"
        sftp = ssh.open_sftp()
        sftp.get_channel().settimeout(SSH_SFTP_TIMEOUT)
        sftp.put(tmp_path, remote_tar)
        sftp.close()

        # 覆盖前先备份服务器现有后端代码（带时间戳，可回滚）
        out, err = run_remote(ssh,
            f"cd {REMOTE_DIR} && mkdir -p backup && "
            f"tar czf backup/backend_$(date +%Y%m%d_%H%M%S).tar.gz "
            f"--exclude='*/__pycache__' --exclude='*/data_cache' "
            f"{' '.join(BACKEND_DIRS)} && echo BACKUP_OK")
        if "BACKUP_OK" not in out:
            print(f"  [FAIL] 服务器现有代码备份失败，中止部署\n{out}\n{err}")
            sys.exit(1)
        print("  [OK] 服务器现有代码已备份到 backup/")

        out, err = run_remote(ssh,
            f"cd {REMOTE_DIR} && tar -xf {remote_tar} && rm {remote_tar} && echo OK")
        if "OK" not in out:
            print(f"  [FAIL] 后端解压失败\n{out}\n{err}")
            sys.exit(1)
        print("  [OK] 后端代码已覆盖")
    finally:
        if os.path.exists(tmp_path):
            os.unlink(tmp_path)


# ---------- 依赖（重建镜像） ----------
def rebuild_image(ssh):
    sftp = ssh.open_sftp()
    sftp.get_channel().settimeout(SSH_SFTP_TIMEOUT)
    for local, remote in [
        ("docker/Dockerfile", f"{REMOTE_DIR}/docker/Dockerfile"),
        ("docker/requirements.lock.txt", f"{REMOTE_DIR}/docker/requirements.lock.txt"),
    ]:
        lp = os.path.join(PROJECT_DIR, local)
        if os.path.exists(lp):
            sftp.put(lp, remote)
    sftp.close()
    print("  重建镜像（pip 装依赖，约 3-5 分钟）...")
    out, err = run_remote(ssh,
        f"cd {REMOTE_DIR} && docker build -t tradingagents:latest docker/ 2>&1 | tail -15",
        timeout=SSH_BUILD_TIMEOUT)
    print(out)
    if "Successfully built" not in out and "naming to docker.io" not in out:
        print(f"  [WARN] 未见成功标记，请检查构建输出\n{err}")
    else:
        print("  [OK] 镜像重建完成")


# ---------- 重启 ----------
def restart(ssh):
    out, err = run_remote(ssh,
        "docker restart tradingagents-backend tradingagents-scheduler && echo RESTART_OK")
    if "RESTART_OK" not in out:
        print(f"  [FAIL] 重启失败\n{out}\n{err}")
        sys.exit(1)
    print("  [OK] backend + scheduler 已重启")


# ---------- 健康检查 / 冒烟 ----------
def wait_for_health(timeout=120):
    url = f"http://{SERVER}/healthz"
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            resp = urllib.request.urlopen(url, timeout=5)
            if resp.status == 200:
                return True
        except Exception:
            pass
        time.sleep(3)
    return False


def smoke_test():
    from datetime import datetime, timedelta
    today = datetime.now().strftime("%Y-%m-%d")
    ago = (datetime.now() - timedelta(days=35)).strftime("%Y-%m-%d")
    url = (f"http://{SERVER}/v1/market/kline?symbol=000001.SH"
           f"&start_date={ago}&end_date={today}&period=weekly")
    try:
        resp = urllib.request.urlopen(url, timeout=15)
        data = json.loads(resp.read().decode())
        n = len(data.get("candles", []))
        print(f"  [{'OK' if 3 <= n <= 12 else 'FAIL'}] K线接口: {n} 条")
        return 3 <= n <= 12
    except Exception as e:
        print(f"  [FAIL] 冒烟测试: {e}")
        return False


# ---------- 主流程 ----------
def main():
    dry_run = "--dry-run" in sys.argv
    force_frontend = "--frontend" in sys.argv
    force_backend = "--backend" in sys.argv
    force_deps = "--deps" in sys.argv

    state = load_state()
    changes = git_changed(state.get("last_commit"))
    if force_frontend or force_backend or force_deps:
        need_frontend = force_frontend or changes["frontend"]
        need_backend = force_backend or changes["backend"]
        need_deps = force_deps or changes["deps"]
    else:
        need_frontend, need_backend, need_deps = \
            changes["frontend"], changes["backend"], changes["deps"]

    if not need_frontend and not need_backend and not need_deps:
        print("[SKIP] 无变更，跳过部署")
        return

    labels = []
    if need_frontend:
        labels.append("前端")
    if need_backend:
        labels.append("后端")
    if need_deps:
        labels.append("依赖")
    print(f">>> 变更: {'+'.join(labels)}")

    if dry_run:
        print("[DRY-RUN] 变更检测完成，不构建/不连接/不部署")
        return

    if need_frontend:
        print(">>> 构建前端...")
        build_frontend()
        print("[OK] 前端构建完成")

    if not SERVER or not PASSWORD:
        print("[FAIL] 未配置服务器凭据：请设置 DEPLOY_SERVER/DEPLOY_PASSWORD 环境变量，"
              "或创建 deploy/deploy.env（见脚本顶部注释）")
        sys.exit(1)

    print(">>> 连接服务器...")
    ssh = paramiko.SSHClient()
    ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    try:
        ssh.connect(SERVER, username=USER, password=PASSWORD,
                    timeout=SSH_CONNECT_TIMEOUT, banner_timeout=SSH_CONNECT_TIMEOUT,
                    auth_timeout=SSH_CONNECT_TIMEOUT)
    except (socket.timeout, paramiko.SSHException, EOFError, OSError) as e:
        print(f"[FAIL] 无法连接 {SERVER}: {e}")
        sys.exit(1)

    try:
        if need_deps:
            print(">>> 重建镜像...")
            rebuild_image(ssh)
        if need_frontend:
            print(">>> 上传前端...")
            upload_frontend(ssh)
        if need_backend:
            print(">>> 覆盖后端代码...")
            upload_backend(ssh)
        if need_backend or need_deps:
            print(">>> 重启服务...")
            restart(ssh)
            if not wait_for_health():
                print("[FAIL] 后端启动超时")
                sys.exit(1)
            print("[OK] 后端已就绪")
            if not smoke_test():
                print("[FAIL] 冒烟测试未通过")
                sys.exit(1)
    except (socket.timeout, paramiko.SSHException, EOFError, OSError) as e:
        print(f"\n[FAIL] 部署中断: {e}")
        sys.exit(1)
    finally:
        ssh.close()

    current = subprocess.run("git rev-parse HEAD", capture_output=True,
                             shell=True, cwd=PROJECT_DIR, text=True).stdout.strip()
    save_state({"last_commit": current})
    print(f"\n[DONE] 部署完成! http://{SERVER}/")


if __name__ == "__main__":
    main()
