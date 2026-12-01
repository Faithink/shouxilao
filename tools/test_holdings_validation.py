"""Exercise real handler methods with a fresh temporary HOME, without opening a server."""
import copy
import importlib
import json
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from holdings_validation import normalize_holdings

valid={'settings':{'favorites':['600941'],'portfolioPrincipal':0,'targets':{'def':0},'future':{'keep':1}},
       'lots':[{'id':'x','code':'600941','date':'2026-01-01','price':1.2,'shares':100,'future':9}],
       'divs':[{'id':'d','code':'600941','date':'2026-01-02','ex':'2026-01-01','amount':0}],
       'sells':[],'future':{'keep':[0,1]}}
assert normalize_holdings(valid)==valid
assert normalize_holdings({'lots':[],'future':42})=={'lots':[],'settings':{},'sells':[],'divs':[],'future':42}
numeric=copy.deepcopy(valid)
numeric['settings'].update({'rf':'1.65','portfolioPrincipal':'100000',
                            'premiums':{'银行':'3.3'},'overrides':{'600941':'4.2'},
                            'targets':{'def':'0'},'future':{'keep':1,'numeric_text':'007'}})
numeric['divs'][0]['future']={'numeric_text':'009'}
numeric_before=copy.deepcopy(numeric)
normalized=normalize_holdings(numeric)
for key,expected in [('rf',1.65),('portfolioPrincipal',100000.0)]:
    assert type(normalized['settings'][key]) is float
    assert normalized['settings'][key]==expected
for key,expected in [('premiums',{'银行':3.3}),('overrides',{'600941':4.2}),('targets',{'def':0.0})]:
    assert normalized['settings'][key]==expected
    assert all(type(value) is float for value in normalized['settings'][key].values())
assert normalized['future']==numeric['future']
assert normalized['settings']['future']==numeric['settings']['future']
assert normalized['lots'][0]['future']==numeric['lots'][0]['future']
assert normalized['divs'][0]['future']==numeric['divs'][0]['future']
assert numeric==numeric_before
print('PASS numeric settings strings become floats; unknown fields and input preserved')
invalid=[None,{}, {'lots':[None]}, {'lots':[],'settings':None}, {'lots':[],'sells':{}},
         {'lots':[],'settings':{'favorites':{}}}, {'lots':[],'settings':{'overrides':[]}},
         {'lots':[],'settings':{'portfolioPrincipal':True}}]
for field,value in [('date','2026-02-30'),('price',float('inf')),('shares',-1),('code',600941),('id','')]:
    x=copy.deepcopy(valid);x['lots'][0][field]=value;invalid.append(x)
x=copy.deepcopy(valid);x['lots'].append(copy.deepcopy(x['lots'][0]));invalid.append(x)
for value in invalid:
    try:normalize_holdings(value)
    except ValueError:pass
    else:raise AssertionError(value)
print('PASS legacy defaults, zero amounts, extensions and',len(invalid),'malformed schemas')

with tempfile.TemporaryDirectory(prefix='shouxi-validation-') as home:
    os.environ['SHOUXI_HOME']=home
    app=importlib.import_module('app')
    assert Path(app.HOLDINGS).is_relative_to(home)
    app.HOLDINGS.parent.mkdir(parents=True,exist_ok=True)
    original=json.dumps(valid,ensure_ascii=False)
    app.HOLDINGS.write_text(original)
    def handler(path,payload,method):
        fake=SimpleNamespace(path=path,_guard=lambda path:True,_body=lambda:json.dumps(payload).encode(),
                             _json=lambda value,status=200:(status,value),_send=lambda *args:None)
        return getattr(app.Handler,method)(fake)
    for value in invalid:
        status,_=handler('/api/holdings',value,'do_PUT')
        assert status==400 and app.HOLDINGS.read_text()==original
    assert handler('/api/holdings',{'lots':[],'future':42},'do_PUT')[0]==200
    saved=json.loads(app.HOLDINGS.read_text())
    assert saved=={'lots':[],'settings':{},'sells':[],'divs':[],'future':42}
    assert app.HOLDINGS.with_suffix('.json.bak').read_text()==original
    app.BACKUP_DIR.mkdir(parents=True,exist_ok=True)
    backup=app.BACKUP_DIR/'holdings-20261126.json'
    backup.write_text('{"lots":[null]}')
    assert handler('/api/backups/restore',{'name':backup.name},'do_POST')[0]==400
    assert json.loads(app.HOLDINGS.read_text())==saved
    backup.write_text('{"lots":[],"future":"legacy"}')
    assert handler('/api/backups/restore',{'name':backup.name},'do_POST')[0]==200
    assert json.loads(app.HOLDINGS.read_text())=={'lots':[],'settings':{},'sells':[],'divs':[],'future':'legacy'}
    print('PASS PUT and automatic restore reject damaged data before overwrite; valid legacy restore atomic')
print('PASS temporary HOME removed; no live server accessed')
