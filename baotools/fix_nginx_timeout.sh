server {
    listen 80;
    server_name 47.239.130.90;

    client_max_body_size 200M;

    error_page 502 /502.json;
    location = /502.json {
        root /etc/nginx;
        internal;
        add_header Content-Type application/json;
    }

    location / {
        proxy_pass http://127.0.0.1:8023;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_read_timeout 1800s;
        proxy_connect_timeout 300s;
        proxy_send_timeout 1800s;
    }
}