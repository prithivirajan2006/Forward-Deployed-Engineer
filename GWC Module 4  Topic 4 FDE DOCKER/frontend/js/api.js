/**
 * REST API client for the Precision Calculator Python backend.
 * Tracks live connection status and round-trip latency for FDE diagnostics.
 */

export class CalcAPI {
  constructor() {
    this.online = false;
    this.lastLatencyMs = null;
    this.baseUrl = window.location.protocol.startsWith("http") ? "" : null;
  }

  async _request(method, path, body = undefined) {
    if (this.baseUrl === null) {
      throw new Error("OFFLINE_FILE_PROTOCOL");
    }
    const start = performance.now();
    const opts = {
      method,
      headers: { "Content-Type": "application/json" },
    };
    if (body !== undefined) {
      opts.body = JSON.stringify(body);
    }

    const res = await fetch(`${this.baseUrl}${path}`, opts);
    this.lastLatencyMs = +(performance.now() - start).toFixed(1);
    const data = await res.json().catch(() => ({}));
    this.online = true;

    if (!res.ok || data.ok === false) {
      const msg = data?.error?.message || `HTTP ${res.status}`;
      const err = new Error(msg);
      err.code = data?.error?.code || "API_ERROR";
      err.status = res.status;
      err.isApiError = true;
      throw err;
    }
    return data;
  }

  async health() {
    try {
      return await this._request("GET", "/api/health");
    } catch (err) {
      if (!err.isApiError) this.online = false;
      throw err;
    }
  }

  async evaluate(expression, { angleMode = "DEG", precision = 15, ans = "0", saveHistory = true, calcMode = "standard" } = {}) {
    return this._request("POST", "/api/evaluate", {
      expression,
      angle_mode: angleMode,
      precision,
      ans,
      save_history: saveHistory,
      calc_mode: calcMode,
    });
  }

  async programmer(payload) {
    return this._request("POST", "/api/programmer", payload);
  }

  async convert(payload) {
    return this._request("POST", "/api/convert", payload);
  }

  async finance(mode, params) {
    return this._request("POST", "/api/finance", { mode, params });
  }

  async plot(payload) {
    return this._request("POST", "/api/advanced/plot", payload);
  }

  async calculus(payload) {
    return this._request("POST", "/api/advanced/calculus", payload);
  }

  async solve(mode, params) {
    return this._request("POST", "/api/advanced/solve", { mode, params });
  }

  async matrix(payload) {
    return this._request("POST", "/api/advanced/matrix", payload);
  }

  async stats(data, mode = "descriptive") {
    return this._request("POST", "/api/advanced/stats", { data, mode });
  }

  async numberTheory(n, m = null) {
    return this._request("POST", "/api/advanced/number-theory", { n, m });
  }

  async complex(payload) {
    return this._request("POST", "/api/advanced/complex", payload);
  }

  async listHistory(query = "", limit = 150) {
    const qs = new URLSearchParams();
    if (query) qs.set("q", query);
    qs.set("limit", String(limit));
    return this._request("GET", `/api/history?${qs.toString()}`);
  }

  async togglePin(id, pinned) {
    return this._request("PATCH", `/api/history/${id}/pin`, { pinned });
  }

  async deleteHistory(id) {
    return this._request("DELETE", `/api/history/${id}`);
  }

  async clearHistory(keepPinned = true) {
    return this._request("DELETE", `/api/history?keep_pinned=${keepPinned ? "true" : "false"}`);
  }

  async getMemory() {
    return this._request("GET", "/api/memory");
  }

  async updateMemory(action, value = "0") {
    return this._request("POST", "/api/memory", { action, value });
  }

  async getPreferences() {
    return this._request("GET", "/api/preferences");
  }

  async updatePreferences(prefs) {
    return this._request("PUT", "/api/preferences", prefs);
  }
}
