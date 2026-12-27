# =================================================================
#
# Authors: Tom Kralidis <tomkralidis@gmail.com>
#
# Copyright (c) 2020 Tom Kralidis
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
"""Unit tests for pycsw.server"""

import configparser
import os
import sys
import threading

import pytest

from pycsw import server

pytestmark = pytest.mark.unit


def test_config_env_vars():

    os.environ['PYCSW_SERVER_URL'] = 'http://localhost:8000'

    cfg = """
    [server]
    home=/home/pycsw
    url=${PYCSW_SERVER_URL}
    """

    parser = configparser.ConfigParser(interpolation=server.EnvInterpolation())
    parser.read_string(cfg)

    assert parser['server']['url'] == 'http://localhost:8000'


def _first_requests_in_parallel(tmpdir, mappings_path, count=20):
    def make_config():
        config = configparser.ConfigParser()
        config.read_dict({
            'server': {'url': 'http://localhost/csw'},
            'repository': {
                'database': 'sqlite:///' + str(tmpdir.join('records.db')),
                'table': 'records',
                'mappings': str(mappings_path),
            },
        })
        return config

    failed = []
    start = threading.Barrier(count)

    def request():
        start.wait()
        csw = server.Csw(make_config(), {'QUERY_STRING': ''})
        if getattr(csw, 'response', None) is not None:
            failed.append(csw.response)

    threads = [threading.Thread(target=request) for _ in range(count)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    return failed


def test_concurrent_first_requests_load_mappings_file(tmpdir):
    # a tiny switch interval makes threads interleave inside the import
    switch_interval = sys.getswitchinterval()
    sys.setswitchinterval(1e-6)
    failed = []
    try:
        # each round uses a new file, so every round is a first load
        for round_ in range(10):
            mappings_path = tmpdir.join('mappings%d.py' % round_)
            mappings_path.write(
                'from pycsw.core.config import StaticContext\n'
                'MD_CORE_MODEL = StaticContext().md_core_model\n'
            )
            failed += _first_requests_in_parallel(tmpdir, mappings_path)
    finally:
        sys.setswitchinterval(switch_interval)

    assert failed == []
