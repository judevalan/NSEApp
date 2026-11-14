// Runtime configuration, loaded before the app bundle.
//
// This file is served as-is and is NOT compiled or bundled, so a deployment can
// replace it (bind-mount / volume) to point the SPA at a different backend
// without rebuilding the image.
//
//   window.__NSEAPP_CONFIG__ = { apiBaseUrl: "https://api.example.com" };
//
// Leaving apiBaseUrl as "" (the default) means same-origin: the SPA calls
// `/api/...` on whatever host served it.
window.__NSEAPP_CONFIG__ = window.__NSEAPP_CONFIG__ || { apiBaseUrl: "" };
