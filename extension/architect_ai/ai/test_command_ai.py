"""Command planner tests: a fake AI service on 127.0.0.1 (Ollama and OpenAI-compatible routes), no network, no keys.

    py -B -m unittest discover -s extension/architect_ai/ai
"""
import json
import os
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer

sys.path.insert(0, os.path.dirname(__file__))
import command_ai as C  # noqa: E402

CATALOG = [{'name': 'room_generator_spaces', 'description': 'list the spaces', 'changes_model': False},
           {'name': 'room_generator_generate', 'description': 'build a space from a photo (args: space, photo)', 'changes_model': True}]


class Fake(BaseHTTPRequestHandler):
    answer = '{}'  # what the "model" says
    seen = []

    def log_message(self, *a):
        pass

    def reply(self, code, data):
        body = json.dumps(data).encode()
        self.send_response(code)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        self.reply(200, {'models': [{'name': 'nomic-embed-text:latest'}, {'name': 'qwen2.5vl:7b'}, {'name': 'llama3.1:8b'}]})

    def do_POST(self):
        req = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        Fake.seen.append((self.path, req, dict(self.headers)))
        if Fake.answer == 'FAIL':
            return self.reply(500, {'error': 'boom'})
        if self.path == '/api/chat':
            return self.reply(200, {'message': {'content': Fake.answer}})
        self.reply(200, {'choices': [{'message': {'content': Fake.answer}}]})


class CommandAI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = HTTPServer(('127.0.0.1', 0), Fake)
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.url = f'http://127.0.0.1:{cls.srv.server_port}'
        C.SETTINGS = os.path.join(tempfile.mkdtemp(), 'none.json')  # never the owner's settings or keys
        for k in ('OPENAI_API_KEY', 'GEMINI_API_KEY', 'GOOGLE_API_KEY', 'ANTHROPIC_API_KEY'):
            os.environ.pop(k, None)

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()

    def plan(self, answer, kind='local', attached=1):
        Fake.answer, Fake.seen = answer, []
        return C.plan({'text': 'make bedroom 3 like this photo', 'catalog': CATALOG,
                       'context': {'attached': ['room.jpg'] * attached}, 'provider': {'kind': kind, 'base_url': self.url}})

    def test_parses_steps_with_the_local_model(self):
        out = self.plan(json.dumps({'reply': 'Building Bedroom 3.', 'steps': [
            {'action': 'room_generator_generate', 'args': {'space': 'Bedroom 3', 'photo': '@photo1'}, 'why': 'the photo'}]}))
        self.assertEqual(out['steps'], [{'action': 'room_generator_generate', 'args': {'space': 'Bedroom 3', 'photo': '@photo1'}, 'why': 'the photo'}])
        self.assertEqual(out['provider_used'], 'local: llama3.1:8b')  # a text model of a preferred family, not the embedder
        self.assertIn('room_generator_generate', Fake.seen[0][1]['messages'][0]['content'])

    def test_unknown_and_code_actions_are_dropped(self):
        out = self.plan(json.dumps({'reply': 'ok', 'steps': [{'action': 'eval', 'args': {'code': 'File.delete'}}, {'action': 'room_generator_spaces'}]}))
        self.assertEqual([s['action'] for s in out['steps']], ['room_generator_spaces'])
        self.assertIn('"eval" is not an ARCHITECT AI action: dropped', out['notes'])

    def test_salvages_fenced_and_cut_off_answers(self):
        out = self.plan('Sure!\n```json\n{"reply": "two", "steps": [{"action": "room_generator_spaces", "args": {}}, {"action": "room_generator_spaces", "ar')
        self.assertEqual(len(out['steps']), 1)
        self.assertEqual(C.salvage('```json\n{"a": 1}\n```'), {'a': 1})

    def test_steps_capped_and_missing_photo_dropped(self):
        many = [{'action': 'room_generator_spaces'}] * 12 + [{'action': 'room_generator_generate', 'args': {'photo': '@photo2'}}]
        out = self.plan(json.dumps({'reply': 'x', 'steps': many}))
        self.assertEqual(len(out['steps']), C.MAX_STEPS)
        self.assertTrue(any('photo 2' in n for n in out['notes']))
        self.assertTrue(any('first 8 of 12' in n for n in out['notes']))

    def test_openai_compatible_local_server_needs_no_key(self):
        out = self.plan(json.dumps({'reply': 'x', 'steps': []}), kind='openai')
        self.assertEqual(Fake.seen[0][0], '/chat/completions')
        self.assertNotIn('Authorization', Fake.seen[0][2])
        self.assertEqual(out['steps'], [])

    def test_cloud_without_key_refused(self):
        with self.assertRaisesRegex(ValueError, 'no key set for anthropic'):
            C.provider_settings({'kind': 'anthropic'})

    def test_reply_file_written_whole_with_error(self):
        d = tempfile.mkdtemp()
        req, rep = os.path.join(d, 'req.json'), os.path.join(d, 'reply.json')
        with open(req, 'w', encoding='utf-8') as f:
            json.dump({'text': 'x', 'catalog': CATALOG, 'provider': {'kind': 'local', 'base_url': self.url}}, f)
        Fake.answer = 'FAIL'
        self.assertEqual(C.main([req, rep]), 0)
        with open(rep, encoding='utf-8') as f:
            self.assertIn('answered 500', json.load(f)['error'])
        self.assertFalse(os.path.exists(rep + '.part'))


if __name__ == '__main__':
    unittest.main()
