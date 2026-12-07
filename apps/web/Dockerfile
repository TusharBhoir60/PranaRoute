FROM node:20-alpine

WORKDIR /app

# Copy package files
COPY package.json package-lock.json* ./

# Install dependencies
RUN npm ci

# Copy application code
COPY . .

# Build the application
RUN npm run build

# Create non-root user
RUN addgroup -g 1000 appuser && adduser -u 1000 -G appuser -D appuser
RUN chown -R appuser:appuser /app
USER appuser

EXPOSE 5173

# Serve the built app (production) or dev (compose overrides)
CMD ["npm", "run", "preview", "--", "--host", "0.0.0.0", "--port", "5173"]