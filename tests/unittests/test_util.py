# =================================================================
#
# Permission is hereby granted, free of charge, to any person
# obtaining a copy of this software and associated documentation
# files (the "Software"), to deal in the Software without
# restriction, including without limitation the rights to use,
# copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the
# Software is furnished to do so, subject to the following
# conditions:
#
# The above copyright notice and this permission notice shall be
# included in all copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND,
# EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES
# OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND
# NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT
# HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY,
# WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING
# FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR
# OTHER DEALINGS IN THE SOFTWARE.
#
# =================================================================
"""Unit tests for pycsw.core.util"""

import sys
import threading

import pytest

from pycsw.core import util

pytestmark = pytest.mark.unit

MAPPINGS = "MD_CORE_MODEL = {'mappings': {'pycsw:Identifier': 'id'}}\n"


@pytest.fixture
def mappings_file(tmp_path):
    path = tmp_path / 'mappings.py'
    path.write_text(MAPPINGS)
    yield str(path)
    util._mappings_modules.pop(str(path), None)


def test_load_mappings_module_from_filepath(mappings_file):
    module = util.load_mappings_module(mappings_file)
    assert module.MD_CORE_MODEL['mappings']['pycsw:Identifier'] == 'id'


def test_load_mappings_module_from_dotted_name():
    module = util.load_mappings_module('pycsw.core.config')
    assert hasattr(module, 'StaticContext')


def test_load_mappings_module_loads_file_once(mappings_file, monkeypatch):
    calls = []
    load_source = util.imp.load_source

    def counting_load_source(name, path):
        calls.append(path)
        return load_source(name, path)

    monkeypatch.setattr(util.imp, 'load_source', counting_load_source)

    first = util.load_mappings_module(mappings_file)
    second = util.load_mappings_module(mappings_file)

    assert first is second
    assert calls == [mappings_file]


def test_load_mappings_module_concurrent_first_calls(mappings_file):
    results, errors = [], []
    start = threading.Barrier(20)
    # a tiny switch interval makes threads interleave inside the import
    switch_interval = sys.getswitchinterval()
    sys.setswitchinterval(1e-6)

    def load():
        start.wait()
        try:
            results.append(util.load_mappings_module(mappings_file))
        except Exception as err:
            errors.append(err)

    threads = [threading.Thread(target=load) for _ in range(20)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    sys.setswitchinterval(switch_interval)

    assert errors == []
    assert len(results) == 20
    assert all(module is results[0] for module in results)


def test_load_mappings_module_missing_file_raises(tmp_path):
    with pytest.raises(FileNotFoundError):
        util.load_mappings_module(str(tmp_path / 'missing.py'))
