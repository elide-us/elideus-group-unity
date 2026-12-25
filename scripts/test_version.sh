#!/usr/bin/env bash
curl -sS -X POST http://localhost:8000/rpc -H 'Content-Type: application/json' -d '{"urn": "urn:public:public:version:1", "params": {}}'
