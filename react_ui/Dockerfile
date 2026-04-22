FROM node:20-alpine
 
# Set the working directory inside the container
WORKDIR /app
 
# Copy package.json and package-lock.json
COPY package*.json ./
 
# Install dependencies
RUN npm install
 
# Copy the rest of the application files
COPY . .

#Expose the port
EXPOSE 5173
 
# Commands to run the app, startDev just builds it with the source map for debugging
CMD ["npm", "run", "containerDev"]
