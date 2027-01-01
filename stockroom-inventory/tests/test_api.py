import pytest
from app import create_app

@pytest.fixture
def client(tmp_path):
    app=create_app(str(tmp_path/'demo.db'))
    app.config.update(TESTING=True,SESSION_COOKIE_SECURE=False)
    return app.test_client()

def test_dashboard(client):
    assert b'Stockroom' in client.get('/').data
    assert client.get('/health').json=={'status':'ok'}

def test_crud(client):
    r=client.post('/api/products',json={'sku':'aa','name':'Box'})
    assert r.status_code==201
    url='/api/products/'+str(r.json['id'])
    assert client.patch(url,json={'name':'Crate'}).json['name']=='Crate'
    assert client.get('/api/products?q=crate').json[0]['sku']=='AA'
    assert client.delete(url).status_code==200
    assert client.get(url).status_code==404

def test_sale(client):
    first=client.get('/api/products').json[0]
    url=f"/api/products/{first['id']}/stock"
    assert client.post(url,json={'delta':-3}).json['stock']==15
    assert client.post(url,json={'delta':-16}).status_code==409
    assert client.get('/api/transactions').json[0]['balance']==15
    assert client.post('/api/reset',json={}).status_code==200
    assert client.get('/api/transactions').json==[]

def test_rollback(client):
    pid=client.get('/api/products').json[0]['id']
    path=f'/api/products/{pid}'
    assert client.post(path+'/stock',json={'delta':7,'reason':''}).status_code==400
    assert client.get(path).json['stock']==18
    assert client.get('/api/transactions').json==[]

@pytest.mark.parametrize('data',[{},[],{'name':'A','sku':' '},{'sku':'X','name':'Test','stock':-2}])
def test_bad_request(client,data):
    assert client.post('/api/products',json=data).status_code==400

def test_duplicate_and_isolation(client):
    p={'name':'Box','sku':'X'}
    assert client.post('/api/products',json=p).status_code==201
    assert client.post('/api/products',json=p).status_code==409
    assert client.application.test_client().post('/api/products',json=p).status_code==201
