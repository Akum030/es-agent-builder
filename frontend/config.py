import os

CONFIG = {
    'aws_access_key': os.getenv('AWS_ACCESS_KEY_ID', 'your-access-key-id'),
    'aws_secret_key': os.getenv('AWS_SECRET_ACCESS_KEY', 'your-secret-access-key'),
    'aws_region': 'us-east-1',
    # Switched from remote IP to localhost to avoid long connection timeouts when remote ES isn't running.
    'es_host': 'http://localhost:9200',
    'es_auth': None,  # or ('username', 'password')
    'chunk_size': 1000,
    'schema_dir': 'schemas/',
    # External user DB API base (no trailing slash)
    'db_api_base': 'http://54.227.251.28:3000'
}
