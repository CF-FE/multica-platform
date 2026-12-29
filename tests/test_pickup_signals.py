from datetime import datetime, timedelta, timezone
import unittest
from uuid import UUID

from unblock.pickup_signals import find_signal
from unblock.pickup import inspect


def ids(*numbers):
    return tuple(str(UUID(int=n)) for n in numbers)


ISSUE, WORKSPACE, PROJECT, LEAD, REVIEWER, OTHER, MEMBER = ids(*range(1, 8))
ROOT, HANDOFF, RETURN, DIRECT, REPLY, SECOND_ROOT, ATTACHMENT = ids(*range(8, 15))
OWNER_RUN, REVIEW_RUN, PICKUP_RUN, REPLACEMENT_RUN = ids(*range(15, 19))
START = datetime(2026, 12, 12, 0, 0, tzinfo=timezone.utc)


def at(seconds):
    return (START + timedelta(seconds=seconds)).isoformat()


def mention(agent):
    return f"[@同事](mention://agent/{agent})"


def post(identifier, parent, author, run, seconds, body, **patch):
    return {
        "id": identifier, "parent_id": parent, "author_id": author, "source_task_id": run,
        "created_at": at(seconds), "updated_at": at(seconds), "content": body,
        "type": "comment", "author_type": "agent", "issue_id": ISSUE, "revision": 1, **patch,
    }


def task(identifier, agent, trigger, start, end, **patch):
    return {
        "id": identifier, "agent_id": agent, "issue_id": ISSUE, "workspace_id": WORKSPACE,
        "trigger_comment_id": trigger, "status": "completed", "created_at": at(start - 1),
        "started_at": at(start), "completed_at": at(end), **patch,
    }


class TestPickupSignals(unittest.TestCase):
    def setUp(self):
        self.card = {"id": ISSUE, "workspace_id": WORKSPACE, "project_id": PROJECT,
                     "status": "in_review", "status_category": "in_review"}
        self.runs = [task(OWNER_RUN, LEAD, ROOT, 2, 30), task(REVIEW_RUN, REVIEWER, HANDOFF, 31, 60)]
        self.posts = [
            post(ROOT, None, MEMBER, None, 0, "原目标", author_type="member"),
            post(HANDOFF, ROOT, LEAD, OWNER_RUN, 10, mention(REVIEWER) + " 请审并回结论。"),
            post(RETURN, HANDOFF, REVIEWER, REVIEW_RUN, 55, "第三方复审已交。请项目负责人核收。",
                 attachments=[{"id": ATTACHMENT, "size_bytes": 104}]),
        ]

    def signal(self, *, lead=LEAD, since=19, now=250, grace=180):
        return find_signal(self.card, lead, self.runs, self.posts, START + timedelta(seconds=since),
                           START + timedelta(seconds=now), grace)

    def test_unmarked_receipt_requires_a_return_not_an_archive(self):
        def get(path, *args, **kwargs):
            return self.runs if "/task-runs?" in path else self.posts

        def check():
            return inspect(get, self.card, LEAD, MEMBER, START, START + timedelta(seconds=250))[0]

        self.assertEqual(check(), "candidate")
        self.posts[2]["content"] = "/note 归档"
        self.assertEqual(check(), "quiet")
        self.posts[2]["content"] = "/note continuation-return.v1"
        self.assertEqual(check(), "candidate")
        self.card["description"] = "全卡暂停"
        self.assertEqual(check(), "quiet")

    def test_directed_return_is_distinct_from_an_older_wait_on_another_root(self):
        def check():
            def get(path, *args, **kwargs):
                return self.runs if "/task-runs?" in path else self.posts
            return inspect(get, self.card, LEAD, MEMBER, START, START + timedelta(seconds=250))[0]

        self.posts.append(post(SECOND_ROOT, None, MEMBER, None, 3, "另一分支等待审批", author_type="member"))
        self.assertEqual(check(), "quiet")  # An undirected legacy result is not enough.
        self.posts[2]["content"] = mention(LEAD) + " 请接回"
        self.assertEqual(check(), "candidate")
        self.posts[-1]["content"] = "无需等待，可以继续"
        self.assertEqual(check(), "candidate")
        self.runs.append(task(PICKUP_RUN, LEAD, RETURN, 62, 73))
        self.assertEqual(check(), "quiet")
        self.runs.pop()
        self.card["description"] = "本卡等待审批"
        self.assertEqual(check(), "quiet")
        self.card["description"] = ""
        original = self.posts[-1]
        for change in (dict(parent_id=ROOT), dict(parent_id=HANDOFF), dict(parent_id=SECOND_ROOT),
                       dict(created_at=at(55), updated_at=at(55)), dict(source_task_id=OWNER_RUN),
                       dict(revision=2), dict(content=f"{HANDOFF} 等待审批"),
                       dict(content="全卡等待审批"), dict(content="暂停本卡"), dict(content="停令"),
                       dict(content="撤权"), dict(content="AUTHZ-REQUEST/1 {}")):
            with self.subTest(change=change):
                self.posts[-1] = dict(original, **change)
                self.assertEqual(check(), "quiet")

    def test_cross_thread_wait_linked_to_handoff_or_review(self):
        def get(path, *args, **kwargs):
            return self.runs if "/task-runs?" in path else self.posts

        self.posts[2]["content"] = mention(LEAD) + " 请接回"
        table = """<!-- coordination-checklist -->
### 推进清单
交付主责：甲
| ID | 交付项 | 状态 | 主责 | 前置 | 下一步或恢复条件 | 依据 |
| --- | --- | --- | --- | --- | --- | --- |
| check | 交付 | 待接 | - | - | 核收 | - |
<!-- /coordination-checklist -->"""
        original = self.runs
        for desc in ("", table):
            self.card["description"] = desc
            for idx, link, when in (
                (0, {"trigger_comment_id": SECOND_ROOT}, 1),
                (0, {"delivered_comment_ids": [SECOND_ROOT]}, 5),
                (0, {"supplement_comment_ids": [SECOND_ROOT]}, 5),
                (1, {"delivered_comment_ids": [SECOND_ROOT]}, 38),
                (1, {"supplement_comment_ids": [SECOND_ROOT]}, 38),
                (1, {"trigger_comment_id": SECOND_ROOT, "delivered_comment_ids": [HANDOFF]}, 29),
            ):
                with self.subTest(table=bool(desc), run=idx, link=link):
                    self.posts[3:] = [post(SECOND_ROOT, None, MEMBER, None, when,
                                           "另一分支等待审批", author_type="member")]
                    self.runs = [dict(r) for r in original]
                    self.assertEqual(inspect(get, self.card, LEAD, MEMBER, START,
                                             START + timedelta(seconds=250))[0], "candidate")
                    self.runs[idx].update(link)
                    self.assertEqual(inspect(get, self.card, LEAD, MEMBER, START,
                                             START + timedelta(seconds=250))[0], "quiet")
                    # The native input may be a reply below the waiting post.
                    self.posts[3]["id"] = DIRECT
                    self.posts.append(post(SECOND_ROOT, DIRECT, MEMBER, None, 41 if idx else when,
                                           "补充上条的依据", author_type="member"))
                    self.assertEqual(inspect(get, self.card, LEAD, MEMBER, START,
                                             START + timedelta(seconds=250))[0], "quiet")
                    self.posts[-1]["parent_id"] = None
                    self.assertEqual(inspect(get, self.card, LEAD, MEMBER, START,
                                             START + timedelta(seconds=250))[0], "candidate")

    def test_attached_return_stable_across_scan_time(self):
        signal = self.signal()
        self.assertEqual(signal["kind"], "return_handoff_missing")
        self.assertEqual(signal["source_id"], RETURN)
        self.assertEqual(signal["source_run_id"], REVIEW_RUN)
        self.assertEqual(signal["at"], at(60))
        self.assertEqual(signal, self.signal(now=300, since=54))

    def test_independent_return_is_not_a_checklist_action(self):
        def get(path, *args, **kwargs):
            return self.runs if "/task-runs?" in path else self.posts

        def check():
            return inspect(get, self.card, LEAD, MEMBER, START, START + timedelta(seconds=250))[0]

        for state in ("完成", "等待"):
            self.card["description"] = f"""<!-- coordination-checklist -->
### 推进清单
交付主责：甲
| ID | 交付项 | 状态 | 主责 | 前置 | 下一步或恢复条件 | 依据 |
| --- | --- | --- | --- | --- | --- | --- |
| separate | 另一项 | {state} | - | - | 等待许可 | 已核 |
<!-- /coordination-checklist -->"""
            self.assertEqual(check(), "candidate")
        self.runs.append(task(PICKUP_RUN, LEAD, RETURN, 65, 78))
        self.assertEqual(check(), "quiet")
        self.runs.pop()
        self.posts.append(post(REPLY, RETURN, LEAD, None, 87, "已收报告。"))
        self.assertEqual(check(), "quiet")
        self.posts.pop()
        self.card["description"] += "\n本卡等待审批"
        self.assertEqual(check(), "quiet")

    def test_rollout_watermark_and_wait(self):
        self.assertIsNone(self.signal(now=239))
        self.assertIsNotNone(self.signal(now=240))
        self.assertIsNone(self.signal(since=56))
        self.assertIsNone(self.signal(now=40))

    def test_silent_attached_return_requires_explicit_marker(self):
        self.posts[2]["content"] = "/note\n\n材料归档，留待复查。"
        self.assertIsNone(self.signal())
        self.posts[2]["content"] = "/note continuation-return.v1\n附件请求负责人核收。"
        self.assertIsNotNone(self.signal())
        self.posts[2].pop("attachments")
        self.assertIsNone(self.signal())

    def test_reference_to_lead_execution_must_match_both_messages_on_same_run(self):
        # CLOU-121 form: execution was attached on a sibling, not re-uploaded.
        self.posts[2].pop("attachments")
        self.posts[2]["content"] = f"核对 {SECOND_ROOT}。\n请负责人沿原号核收此限定结论。"
        self.posts.append(post(SECOND_ROOT, ROOT, LEAD, OWNER_RUN, 8, "原件",
                               attachments=[{"id": ATTACHMENT, "size_bytes": 104}]))
        self.assertIsNone(self.signal())
        self.posts[1]["content"] += " " + SECOND_ROOT
        self.assertEqual(self.signal()["source_id"], RETURN)
        self.posts[-1]["source_task_id"] = REVIEW_RUN
        self.assertIsNone(self.signal())
        self.posts[-1]["source_task_id"] = OWNER_RUN
        self.posts.append(post(REPLY, RETURN, MEMBER, None, 95, mention(LEAD), author_type="member"))
        self.assertIsNone(self.signal())

    def test_report_for_owner_with_files_then_later_pickup(self):
        self.posts[2]["content"] = "同版报告。供负责人核收，整卡状态不变。"
        self.assertEqual(self.signal()["kind"], "return_handoff_missing")
        self.posts.append(post(REPLY, RETURN, LEAD, None, 87, "已收报告。"))
        self.assertIsNone(self.signal())

    def test_ordinary_archival_attachment_does_not_trigger_review(self):
        self.posts[2]["content"] = "两处模型原始回覆随附。负责人可沿原授权保留听感项接续。"
        self.assertIsNone(self.signal())
        self.posts[2]["content"] = "continuation-return.v1\n请沿当前原件核收。"
        self.assertEqual(self.signal()["kind"], "return_handoff_missing")

    def test_unattached_handoff_needs_a_genuine_native_owner_mention(self):
        self.posts[2].pop("attachments")
        for body in ("请负责人核收", f"> {mention(LEAD)} 原话", f"`{mention(LEAD)}`",
                     f"```md\n{mention(LEAD)}\n```", f"/note 请 {mention(LEAD)} 核收",
                     f"{mention(LEAD)} {mention(OTHER)}"):
            with self.subTest(body=body):
                self.posts[2]["content"] = body
                self.assertIsNone(self.signal())
        self.posts[2]["content"] = f"{mention(LEAD)} 请核收。"
        self.assertEqual(self.signal()["kind"], "directed_pickup_missing")

    def test_same_ancestor_separate_comment_direct_run_and_receipt(self):
        self.posts.append(post(DIRECT, HANDOFF, REVIEWER, REVIEW_RUN, 58,
                               f"{mention(LEAD)} 核收原回件 {RETURN}。"))
        signal = self.signal()
        self.assertEqual(signal["source_id"], DIRECT)
        self.runs.append(task(PICKUP_RUN, LEAD, DIRECT, 64, 80))
        self.assertIsNone(self.signal())
        self.posts.append(post(REPLY, DIRECT, LEAD, PICKUP_RUN, 72, "原件已核。"))
        self.assertIsNone(self.signal())

    def test_native_delivery_and_supplement_suppress_without_direct_trigger(self):
        for field in ("delivered_comment_ids", "supplement_comment_ids"):
            with self.subTest(field=field):
                self.runs.append(task(PICKUP_RUN, LEAD, ROOT, 65, 90, **{field: [RETURN]}))
                self.assertIsNone(self.signal())
                self.runs.pop()

    def test_failed_pickup_observes_end_and_does_not_ignore_receipt(self):
        self.posts[2]["content"] += f" {mention(LEAD)} 请核收。"
        self.runs.append(task(PICKUP_RUN, LEAD, RETURN, 62, 110, status="failed"))
        self.assertIsNone(self.signal(now=289))
        self.assertEqual(self.signal(now=290)["at"], at(110))
        self.posts.append(post(REPLY, RETURN, LEAD, PICKUP_RUN, 98, "已接手并回账。"))
        self.assertIsNone(self.signal(now=290))

    def test_unrelated_owner_reply_not_pickup(self):
        self.posts.extend([
            post(SECOND_ROOT, None, MEMBER, None, 10, "另一项", author_type="member"),
            post(REPLY, SECOND_ROOT, LEAD, None, 100, "另一项已经结案。"),
        ])
        self.assertIsNotNone(self.signal())
        self.posts[-1]["parent_id"] = RETURN
        self.assertIsNone(self.signal())

    def test_owner_exact_reference_on_a_different_branch_protects_the_return(self):
        self.posts.extend([
            post(SECOND_ROOT, None, MEMBER, None, 10, "另一项", author_type="member"),
            post(REPLY, SECOND_ROOT, LEAD, None, 100, f"已办理原回件 {RETURN}。"),
        ])
        self.assertIsNone(self.signal())

    def test_apparent_late_return_is_ignored_after_a_new_attempt(self):
        self.runs.append(task(REPLACEMENT_RUN, REVIEWER, HANDOFF, 61, 77))
        self.assertIsNone(self.signal())

    def test_changed_owner_or_closed_and_paused(self):
        self.assertIsNone(self.signal(lead=OTHER))
        for status in ("paused", "closed", "done", "cancelled"):
            with self.subTest(status=status):
                self.card["status"] = status
                self.assertIsNone(self.signal())

    def test_unverified_scope_or_authorship_never_produces_a_signal(self):
        for patch in (
            {"author_type": "member"}, {"author_id": MEMBER}, {"source_task_id": OWNER_RUN},
            {"revision": 2}, {"updated_at": at(57)}, {"parent_id": ROOT},
            {"deleted_at": at(56)}, {"resolved_at": at(56)}, {"folded_count": 1},
            {"content_truncated": True}, {"issue_id": PROJECT}, {"parent_id": SECOND_ROOT},
        ):
            with self.subTest(patch=patch):
                original = self.posts[2]
                self.posts[2] = {**original, **patch}
                self.assertIsNone(self.signal())
                self.posts[2] = original
        self.posts[1]["source_task_id"] = None
        self.assertIsNone(self.signal())

    def test_unresolved_activity_and_duplicate_ids_fail_closed(self):
        for status in ("queued", "deferred", "running", "waiting_local_directory", "unknown"):
            with self.subTest(status=status):
                self.runs.append(task(PICKUP_RUN, OTHER, ROOT, 62, 110, status=status))
                self.assertIsNone(self.signal())
                self.runs.pop()
        self.posts.append(self.posts[-1].copy())
        self.assertIsNone(self.signal())

    def test_stop_or_cancellation_on_same_return_respected(self):
        for status in ("cancelled", "canceled", "stopped"):
            with self.subTest(status=status):
                self.runs.append(task(PICKUP_RUN, LEAD, RETURN, 62, 110, status=status))
                self.assertIsNone(self.signal(now=300))
                self.runs.pop()

    def test_original_supplement_relationship_can_supply_worker_duty(self):
        self.runs[1]["trigger_comment_id"] = ROOT
        self.runs[1]["supplement_comment_ids"] = [HANDOFF]
        self.assertIsNotNone(self.signal())
        self.runs[1]["supplement_comment_ids"] = "unknown"
        self.assertIsNone(self.signal())


if __name__ == "__main__":
    unittest.main()
