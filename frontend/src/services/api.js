import axios from 'axios';

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000';

const apiClient = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
  timeout: 180000,
});

const formatApiError = (error) => {
  if (error.response) {
    let data = error.response.data;

    // Handle Blob error responses from responseType: 'blob' endpoints
    if (data instanceof Blob) {
      return new Error(`Server responded with status ${error.response.status}`);
    }

    const detail = data?.detail;
    if (Array.isArray(detail)) {
      const formatted = detail.map((err) => `${err.loc.slice(-1)[0]}: ${err.msg}`).join(', ');
      return new Error(formatted);
    }
    return new Error(detail || `Server responded with status ${error.response.status}`);
  } else if (error.code === 'ECONNABORTED' || error.code === 'ETIMEDOUT') {
    return new Error(
      `Request timed out after ${Math.round((apiClient.defaults.timeout || 180000) / 1000)}s while running the multi-agent pipeline.`
    );
  } else if (error.request) {
    return new Error('Unable to reach the backend server. Ensure FastAPI is running on ' + API_BASE_URL);
  }
  return new Error(error.message || 'An unexpected error occurred.');
};

const parseBlobError = async (error) => {
  const data = error?.response?.data;
  if (data instanceof Blob) {
    try {
      const text = await data.text();
      const parsed = JSON.parse(text);
      if (parsed?.detail) {
        return new Error(
          Array.isArray(parsed.detail)
            ? parsed.detail.map((err) => `${err.loc.slice(-1)[0]}: ${err.msg}`).join(', ')
            : parsed.detail
        );
      }
    } catch {
      // Fall through to standard formatting
    }
  }
  return formatApiError(error);
};

export const extractStartupIdea = async (ideaPayload) => {
  try {
    const response = await apiClient.post('/api/ideas/extract', ideaPayload, {
      timeout: 5 * 60 * 1000,
    });
    return response.data;
  } catch (error) {
    if (error.code === 'ECONNABORTED' || error.code === 'ETIMEDOUT') {
      throw new Error('Analysis timed out while waiting for the research agents. Please try again.', { cause: error });
    }
    throw formatApiError(error);
  }
};

export const askStartupAdvisor = async ({ message, context, history = [] }) => {
  try {
    const response = await apiClient.post('/api/ideas/advise', {
      message,
      context,
      history,
    });
    return response.data;
  } catch (error) {
    throw formatApiError(error);
  }
};

export const generateStartupReport = async (reportPayload) => {
  try {
    const response = await apiClient.post('/api/ideas/report/generate', reportPayload);
    return response.data;
  } catch (error) {
    throw formatApiError(error);
  }
};

export const downloadStartupReportPdf = async (reportPayload, mode = 'color') => {
  const normalizedMode = mode === 'bw' ? 'bw' : 'color';
  try {
    const response = await apiClient.post('/api/ideas/report/download', reportPayload, {
      params: { mode: normalizedMode },
      responseType: 'blob',
    });
    return response.data;
  } catch (error) {
    throw await parseBlobError(error);
  }
};

export default apiClient;