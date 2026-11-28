"""Multiplex commands to a real browser; never sends business HTTP from Python."""
from concurrent.futures import Future
import itertools
import json
from pathlib import Path
import subprocess
import threading


class FrontendContractError(RuntimeError):
    pass


class FrontendRequestError(OSError):
    def __init__(self, error):
        super().__init__(error.get('code', 'FRONTEND_REQUEST_FAILED'))
        self.http_status = error.get('httpStatus')
        self.evidence = error.get('evidence')


class BrowserTransport:
    def __init__(self, args):
        if not args.execute:
            raise FrontendContractError('Browser startup requires explicit --execute')
        self.args = args
        self._lock = threading.Lock()
        self._ids = itertools.count(1)
        ready = Future()
        self._pending = {0: ready}
        config = {'platformUrl': args.platform_url, 'concurrency': args.concurrency, 'timeout': args.timeout,
                  'playwrightModule': str(args.playwright_module), 'browserChannel': args.browser_channel,
                  'browserExecutable': str(args.browser_executable) if args.browser_executable else None}
        self.process = subprocess.Popen([args.node, str(Path(__file__).with_name('browser_worker.cjs')), json.dumps(config)],
                                        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                        text=True, encoding='utf-8', bufsize=1)
        self._reader = threading.Thread(target=self._read, daemon=True)
        self._reader.start()
        self._stderr = threading.Thread(target=self._drain_errors, daemon=True)
        self._stderr.start()
        try:
            self.metadata = ready.result(timeout=300)
            if self.metadata.get('transport') != 'platform-browser-flowRun-v1' or self.metadata.get('endpoint') != args.flow_url:
                raise FrontendContractError('Unexpected frontend runtime identity')
        except BaseException:
            self.close()
            raise

    def _drain_errors(self):
        for _ in self.process.stderr:
            pass

    def _read(self):
        try:
            for line in self.process.stdout:
                message = json.loads(line)
                with self._lock:
                    future = self._pending.pop(message.get('id'), None)
                if future is None:
                    raise FrontendContractError('Unexpected browser response ID')
                error = message.get('error')
                if error:
                    if error.get('code') == 'FRONTEND_REQUEST_FAILED':
                        future.set_exception(FrontendRequestError(error))
                    else:
                        future.set_exception(FrontendContractError(error.get('message', error['code'])))
                else:
                    future.set_result(message['result'])
        except BaseException as error:
            self._fail(error)
        finally:
            self._fail(FrontendContractError('Browser transport disconnected; no direct-backend fallback'))

    def _fail(self, error):
        with self._lock:
            futures, self._pending = list(self._pending.values()), {}
        for future in futures:
            if not future.done():
                future.set_exception(error)

    def call(self, operation, **payload):
        future = Future()
        with self._lock:
            if self.process.poll() is not None:
                raise FrontendContractError('Browser transport is not running')
            identity = next(self._ids)
            self._pending[identity] = future
            self.process.stdin.write(json.dumps({'id': identity, 'op': operation, **payload}, ensure_ascii=False) + '\n')
            self.process.stdin.flush()
        try:
            return future.result(timeout=self.args.timeout + 30)
        except TimeoutError as error:
            self.close()
            raise FrontendContractError('Browser transport timed out; inspect inflight records before resuming') from error

    def health(self):
        return self.call('health')

    def run(self, arm, sample, table):
        return self.call('run', input={'arm': arm, 'question': sample['question'], 'table': table})

    def close(self):
        if self.process.poll() is None:
            try:
                self.process.stdin.close()
                self.process.wait(timeout=10)
            except (OSError, subprocess.TimeoutExpired):
                self.process.terminate()
                try:
                    self.process.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    self.process.kill()
        self._fail(FrontendContractError('Browser transport closed'))

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()
