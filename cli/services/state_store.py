"""Wizard state persistence (workspaces/.aic-state.yaml).

状态文件采用原子写：同目录临时文件 + os.replace，避免进程中断留下半截
YAML。除 wizard 偏好字段（last_project 等）外，支持独立的 `session` 子树，
用来记录一次运行会话的 exit_code 与产物快照，不与偏好字段混用。
"""

import os
import sys
import tempfile
from datetime import datetime
from pathlib import Path

from cli.utils.yaml import load_yaml, save_yaml


class StateStore:

    def __init__(self, path):

        self.path = Path(path)

        self.data = self._load()

    def _load(self):

        try:

            return load_yaml(
                self.path
            ) or {}

        except FileNotFoundError:

            # 首次运行/尚未写入：无状态文件属**正常**，不告警
            return {}

        except Exception as exc:

            # fail loud：状态文件**存在但损坏/不可读**不得静默当作"无状态"
            # （否则默认项目高亮/最近目标等记忆静默丢失，行为难以解释）
            print(
                f"[aic] WARN: 读取状态文件失败 {self.path}: {exc}",
                file=sys.stderr
            )

            return {}

    def save(self):
        """原子保存：先写同目录临时文件，再 os.replace 覆盖正式文件。"""

        tmp_path = None

        try:

            self.path.parent.mkdir(
                parents=True,
                exist_ok=True
            )

            fd, tmp_name = tempfile.mkstemp(
                prefix=f".{self.path.name}.",
                suffix=".tmp",
                dir=str(self.path.parent)
            )

            os.close(fd)

            tmp_path = Path(tmp_name)

            save_yaml(
                tmp_path,
                self.data
            )

            os.replace(tmp_path, self.path)

            tmp_path = None

        except OSError as exc:

            print(
                f"[aic] WARN: 写入状态文件失败 {self.path}: {exc}",
                file=sys.stderr
            )

        finally:

            # 中断（KeyboardInterrupt）或写入失败都不得留下临时文件
            if tmp_path is not None:

                try:
                    tmp_path.unlink()
                except FileNotFoundError:
                    pass

    def get(self, *keys, default=None):

        node = self.data

        for key in keys:

            if not isinstance(node, dict):
                return default

            node = node.get(key)

            if node is None:
                return default

        return node

    def set(self, *keys, value):

        node = self.data

        for key in keys[:-1]:

            node = node.setdefault(key, {})

        node[keys[-1]] = value

    # ---- session 子树：编排状态，与 wizard 偏好字段隔离 ----

    @staticmethod
    def _iso_now(now=None):

        stamp = now or datetime.now()

        return stamp.isoformat(timespec="seconds")

    def start_session(self, workflow, target=None, values=None,
                      artifacts_before=None, now=None):
        """初始化 session.current，返回可回传 end_session 的 session_id。"""

        stamp = self._iso_now(now)

        session_id = "-".join(
            part
            for part in (stamp, workflow, target)
            if part
        )

        current = {
            "id": session_id,
            "workflow": workflow,
            "target": target,
            "started_at": stamp,
            "ended_at": None,
            "exit_code": None,
            "artifacts_before": artifacts_before or [],
            "artifacts_after": None,
        }

        if isinstance(values, dict):
            current["values"] = values

        session = self.data.setdefault("session", {})

        session["current"] = current

        self.save()

        return session_id

    def end_session(self, session_id, exit_code=None,
                    artifacts_before=None, artifacts_after=None, now=None):
        """结束 session.current；保留历史副本并原子落盘。"""

        session = self.data.setdefault("session", {})

        current = session.get("current")

        if not isinstance(current, dict):
            raise ValueError("no active session to end")

        if current.get("id") != session_id:
            raise ValueError(
                f"session id mismatch: {current.get('id')!r} != {session_id!r}"
            )

        current["ended_at"] = self._iso_now(now)
        current["exit_code"] = exit_code

        if artifacts_before is not None:
            current["artifacts_before"] = artifacts_before

        if artifacts_after is not None:
            current["artifacts_after"] = artifacts_after

        history = session.setdefault("history", [])

        history.append(dict(current))

        self.save()

        return dict(current)
