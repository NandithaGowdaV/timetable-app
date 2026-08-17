from flask import Flask

app = Flask(__name__)

print("Has before_first_request?", hasattr(app, 'before_first_request'))
