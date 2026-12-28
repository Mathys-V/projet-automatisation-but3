FROM nginx:1.27-alpine

RUN rm -rf /usr/share/nginx/html/*

COPY nginx/default.conf.template /etc/nginx/templates/default.conf.template
COPY src/ /usr/share/nginx/html/

EXPOSE 80
