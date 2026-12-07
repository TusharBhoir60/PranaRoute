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
# The node:20-alpine base image already ships a non-root `node` user
# (uid/gid 1000), so reuse it instead of creating a conflicting uid.
RUN chown -R node:node /app
USER node

EXPOSE 5173

# Serve the built app (production) or dev (compose overrides)
CMD ["npm", "run", "preview", "--", "--host", "0.0.0.0", "--port", "5173"]