
# -*- coding: utf-8 -*-
import os
os.environ['PYTHONDONTWRITEBYTECODE'] = '1'

import sys
print("Starting clean server...")

import uvicorn
from main import app

if __name__ == "__main__":
    print("Uvicorn starting...")
    uvicorn.run(app, host="0.0.0.0", port=8023)
