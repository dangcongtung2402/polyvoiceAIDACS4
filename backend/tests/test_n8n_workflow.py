import json
import shutil
import subprocess
import unittest
from pathlib import Path


class WorkflowContractTests(unittest.TestCase):
    def test_workflow_has_one_complete_response_path_and_bounded_retries(self):
        workflow = json.loads((Path(__file__).resolve().parents[2] / "n8n/polyvoice_n8n_workflow.json").read_text(encoding="utf-8-sig"))
        self.assertEqual(len(workflow["nodes"]), 7)
        webhook, *middle, response = workflow["nodes"]
        self.assertEqual(webhook["parameters"]["path"], "polyvoice-process")
        self.assertEqual(webhook["parameters"]["responseMode"], "responseNode")
        self.assertEqual(response["parameters"]["options"]["responseCode"], 200)
        for index, node in enumerate(workflow["nodes"]):
            self.assertTrue(node["retryOnFail"])
            self.assertEqual(node["maxTries"], 3)
            if index < 6:
                edge = workflow["connections"][node["name"]]["main"][0][0]
                self.assertEqual(edge["node"], workflow["nodes"][index + 1]["name"])

    @unittest.skipUnless(shutil.which("node"), "Node required to execute n8n guardrail JavaScript")
    def test_code_node_rejects_bad_inputs_and_drops_untrusted_callback_fields(self):
        path = Path(__file__).resolve().parents[2] / "n8n/polyvoice_n8n_workflow.json"
        javascript = r"""
const fs = require('node:fs');
const assert = require('node:assert/strict');
const workflow = JSON.parse(fs.readFileSync(process.argv[1], 'utf8').replace(/^\uFEFF/, ''));
const run = new Function('$json', '$execution', workflow.nodes[1].parameters.jsCode);
const input = {video_id:'00000000-0000-4000-8000-000000000001',task_id:'00000000-0000-4000-8000-000000000002',duration_sec:120.5,source_lang:'auto',target_lang:'vi',pipeline_token:'capability-placeholder-for-local-test-only',callback_url:'http://untrusted.invalid'};
const valid = run({body:input}, {id:'123'})[0].json;
assert.equal(valid.video_id,input.video_id);
assert.equal(valid.callback_url,undefined);
assert.ok(valid.TRANSID.startsWith('PV-123-'));
assert.ok(Number.isFinite(Date.parse(valid.TIMESTAMP)));
for (const change of [{duration_sec:NaN},{duration_sec:Infinity},{duration_sec:0},{duration_sec:-1},{target_lang:'invalid'},{video_id:'../../private'},{pipeline_token:''}]) {
  assert.throws(() => run({body:{...input,...change}}, {id:'123'}));
}
"""
        subprocess.run([shutil.which("node"), "-e", javascript, str(path)], check=True, capture_output=True, text=True, timeout=10)
