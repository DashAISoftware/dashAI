import React, { useState } from "react";
import Alert from "@mui/material/Alert";
import Box from "@mui/material/Box";
import Button from "@mui/material/Button";
import Link from "@mui/material/Link";
import TextField from "@mui/material/TextField";
import { Link as RouterLink, useLocation, useNavigate } from "react-router-dom";

import AuthCard from "../mem-utils/AuthCard";
import PasswordField from "../mem-utils/PasswordField";
import { useSession } from "../mem-utils/SessionContext";

export default function LogIn() {
  const navigate = useNavigate();
  const location = useLocation();
  const { login } = useSession();

  // RequireAuth tells when the session expired
  const sessionExpired = location.state?.reason === "expired";

  // Email or nickname; the backend tells them apart by the "@"
  const [identifier, setIdentifier] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState(null);

  const invalid = identifier === "" || password === "";

  const handleSubmit = async (event) => {
    event.preventDefault();
    try {
      await login(identifier, password);
      // Logging in always opens the main portal
      navigate("/app", { replace: true });
    } catch (loginError) {
      setError(loginError.message);
    }
  };

  return (
    <AuthCard
      title="Iniciar sesión"
      subtitle="Ingresa con tu cuenta de DashAI"
      footer={
        <>
          ¿No tienes una cuenta?{" "}
          <Link component={RouterLink} to="/app/register">
            Regístrate
          </Link>
        </>
      }
    >
      {sessionExpired && (
        <Alert severity="warning" sx={{ mb: 3 }}>
          Tu sesión expiró o fue cerrada. Inicia sesión nuevamente.
        </Alert>
      )}

      {error && (
        <Alert severity="error" sx={{ mb: 3 }}>
          {error}
        </Alert>
      )}

      <Box component="form" onSubmit={handleSubmit}>
        <TextField
          label="Correo electrónico o nickname"
          autoComplete="username"
          value={identifier}
          onChange={(event) => {
            setIdentifier(event.target.value.trim());
            setError(null);
          }}
          size="small"
          fullWidth
          autoFocus={!identifier}
        />

        <PasswordField
          label="Contraseña"
          autoComplete="current-password"
          value={password}
          onChange={(event) => {
            setPassword(event.target.value);
            setError(null);
          }}
          autoFocus={Boolean(identifier)}
          sx={{ mt: 2 }}
        />

        <Button
          type="submit"
          variant="contained"
          fullWidth
          disableElevation
          disabled={invalid}
          sx={{ mt: 3, textTransform: "none" }}
        >
          Iniciar sesión
        </Button>
      </Box>
    </AuthCard>
  );
}
