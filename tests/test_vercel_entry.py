from fastapi import FastAPI


def test_vercel_entrypoint_exports_app():
    from api.index import app
    assert isinstance(app, FastAPI)
