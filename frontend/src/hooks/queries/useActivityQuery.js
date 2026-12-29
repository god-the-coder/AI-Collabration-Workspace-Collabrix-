import { useQuery } from "@tanstack/react-query";
import { myActivityWS } from "../../api/activity.api";
import { queryKeys } from "../../lib/queryClient";

export function useMyActivityQuery(page = 1) {
  return useQuery({
    queryKey: queryKeys.activity.me(page),
    queryFn: async () => {
      const res = await myActivityWS(page);
      return res.data;
    },
  });
}
