import os
import secrets
from flask import Flask, request, session, jsonify
from werkzeug.exceptions import HTTPException
from core import Inventory, Problem

def create_app(path=None):
    app=Flask(__name__)
    app.config.update(SECRET_KEY=os.getenv('SECRET_KEY') or secrets.token_hex(32),
                      SESSION_COOKIE_SAMESITE='Lax',SESSION_COOKIE_HTTPONLY=True,
                      SESSION_COOKIE_SECURE=os.getenv('RENDER')=='true',MAX_CONTENT_LENGTH=4096)
    repo=Inventory(path or os.getenv('DB_PATH','inventory.db'))

    @app.get('/')
    def home():
        return app.send_static_file('index.html')

    @app.get('/health')
    def health():
        return {'status':'ok'}

    @app.errorhandler(HTTPException)
    @app.errorhandler(Problem)
    def error(exc):
        if isinstance(exc,Problem):
            return jsonify(error=str(exc)),exc.status
        return jsonify(error=exc.description),exc.code

    @app.after_request
    def headers(response):
        response.headers['Cache-Control']='no-store'
        response.headers['X-Content-Type-Options']='nosniff'
        response.headers['Content-Security-Policy']="default-src 'self'; frame-ancestors 'none'; base-uri 'none'"
        return response

    @app.route('/api/<path:resource>',methods=['GET','POST','PATCH','DELETE'])
    def api(resource):
        body={}
        if request.method in ('POST','PATCH'):
            body=request.get_json()
            if not isinstance(body,dict):
                raise Problem(400,'A JSON object is required.')
        key=session.setdefault('store',secrets.token_hex(16))
        result,status=repo.request(key,'GET' if request.method=='HEAD' else request.method,
                                   resource,body,request.args)
        return jsonify(result),status
    return app

if __name__=='__main__':
    create_app().run()
