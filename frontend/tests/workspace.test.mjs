import test from "node:test";
import assert from "node:assert/strict";
import {
  createAutosave,
  legacyWorkspace,
  workspaceStep,
  emptyWorkspace,
  demoWorkspace,
} from "../schedule-model.js";
const wait = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

test("自動儲存防抖只送最新快照", async () => {
  const calls = [],
    statuses = [];
  const saver = createAutosave(
    async (value) => calls.push(value),
    (s) => statuses.push(s),
    20,
  );
  const value = { n: 1 };
  saver.mark(value);
  value.n = 2;
  saver.mark(value);
  assert.equal(saver.dirty(), true);
  await wait(60);
  assert.deepEqual(calls, [{ n: 2 }]);
  assert.equal(saver.dirty(), false);
  assert.equal(statuses.at(-1), "已儲存");
});

test("失敗保留未儲存狀態，手動重試仍送最新資料", async () => {
  let fail = true;
  const calls = [],
    statuses = [];
  const saver = createAutosave(
    async (value) => {
      calls.push(value);
      if (fail) throw Error();
    },
    (s) => statuses.push(s),
    1000,
  );
  saver.mark({ n: 1 });
  assert.equal(await saver.flush(), false);
  assert.equal(saver.dirty(), true);
  assert.equal(statuses.at(-1), "儲存失敗，重試");
  saver.mark({ n: 2 });
  fail = false;
  assert.equal(await saver.flush(), true);
  assert.deepEqual(calls, [{ n: 1 }, { n: 2 }]);
  assert.equal(saver.dirty(), false);
});

test("寫入中修改依序保存，不以過期回應宣稱全部已儲存", async () => {
  let finish;
  const calls = [],
    statuses = [];
  const saver = createAutosave(
    async (value) => {
      calls.push(value);
      if (calls.length === 1)
        await new Promise((resolve) => {
          finish = resolve;
        });
    },
    (s) => statuses.push(s),
    1000,
  );
  saver.mark({ n: 1 });
  const pending = saver.flush();
  saver.mark({ n: 2 });
  assert.equal(saver.dirty(), true);
  finish();
  await pending;
  assert.deepEqual(calls, [{ n: 1 }, { n: 2 }]);
  assert.equal(saver.dirty(), false);
  assert.equal(statuses.filter((s) => s === "已儲存").length, 1);
});

test("僅伺服器未建立工作區且舊資料有效時提示匯入", () => {
  const raw = JSON.stringify(demoWorkspace());
  assert.deepEqual(legacyWorkspace(null, raw), demoWorkspace());
  assert.equal(legacyWorkspace(emptyWorkspace(), raw), null);
  for (const raw of [null, "{", "{}", "null"])
    assert.equal(legacyWorkspace(null, raw), null);
});

test("空狀態依員工、班別、需求順序引導", () => {
  const w = emptyWorkspace();
  assert.equal(workspaceStep(w).page, "workers");
  w.workers = demoWorkspace().workers;
  assert.equal(workspaceStep(w).page, "types");
  w.types = demoWorkspace().types;
  assert.equal(workspaceStep(w).page, "demand");
  w.demand = demoWorkspace().demand;
  assert.equal(workspaceStep(w), null);
});
