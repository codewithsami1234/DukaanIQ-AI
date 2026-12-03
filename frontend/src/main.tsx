import React from "react";
import ReactDOM from "react-dom/client";
import { BrowserRouter } from "react-router-dom";
import App from "./App";
import { AuthProvider } from "./hooks/useAuth";
import { productionApiUrlProblem } from "./production";
import "./index.css";

const apiUrlProblem = productionApiUrlProblem(import.meta.env.VITE_API_URL, import.meta.env.PROD);
if (apiUrlProblem) {
  throw new Error(apiUrlProblem);
}

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <BrowserRouter>
      <AuthProvider>
        <App />
      </AuthProvider>
    </BrowserRouter>
  </React.StrictMode>,
);
