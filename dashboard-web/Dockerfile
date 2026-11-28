FROM node:20-alpine

WORKDIR /workspace/dashboard-web

COPY dashboard-web/package*.json ./
RUN npm ci

COPY dashboard-web/ ./
COPY ml_model/delivery/chart_data.json /workspace/ml_model/delivery/chart_data.json

COPY ml_model/shared/offer_rules.json /workspace/ml_model/shared/offer_rules.json

EXPOSE 5173

CMD ["npm", "run", "dev", "--", "--host", "0.0.0.0"]
