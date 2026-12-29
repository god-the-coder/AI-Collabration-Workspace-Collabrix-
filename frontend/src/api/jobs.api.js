import axiosInstance from "./axios";

export function getJobStatus(jobId, signal) {
  return axiosInstance.get(`/jobs/${jobId}/`, { signal });
}

export function retryJob(jobId) {
  return axiosInstance.post(`/jobs/${jobId}/retry/`);
}
