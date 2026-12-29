import { useQuery, useQueryClient } from "@tanstack/react-query";
import { getGlobalTasks } from "../../api/task.api";
import { queryKeys } from "../../lib/queryClient";

export function useGlobalTasksQuery() {
  return useQuery({
    queryKey: queryKeys.tasks.global,
    queryFn: async () => {
      const res = await getGlobalTasks();
      return res.data;
    },
  });
}

export function useInvalidateTasks() {
  const qc = useQueryClient();
  return () => {
    qc.invalidateQueries({ queryKey: queryKeys.tasks.global });
    qc.invalidateQueries({ queryKey: queryKeys.projects.all });
  };
}
