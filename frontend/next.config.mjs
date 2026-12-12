const api = process.env.API_URL || "http://localhost:8000";
export default {
  output: "standalone",
  rewrites: async () => [{ source: "/api/:path*", destination: `${api}/api/:path*` }],
};
