import { useQuery } from "@tanstack/react-query";
import { globalProjects } from "../../api/project.api";
import { queryKeys } from "../../lib/queryClient";

export function useGlobalProjectsQuery() {
  return useQuery({
    queryKey: queryKeys.projects.all,
    queryFn: async () => {
      const res = await globalProjects();
      return res.data;
    },
  });
}
