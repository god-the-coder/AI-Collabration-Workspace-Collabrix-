import React, { useEffect, useState } from 'react';
import ActivityFeed from '../../../components/common/ActivityFeed';
import { projectActivity } from '../../../api/project.api';
import { extractApiError } from '../../../utils/apiError';

/* ======================================================================
   components/RecentActivity.jsx
   Recent project activity — fetched from the audit API, scoped to the
   current project.
====================================================================== */

export default function RecentActivity({ projectId }) {
  const [events, setEvents] = useState([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    if (!projectId) {
      setIsLoading(false);
      return;
    }

    let cancelled = false;

    const fetchActivity = async () => {
      try {
        setIsLoading(true);
        setError(null);

        const response = await projectActivity(projectId);
        if (!cancelled) {
          setEvents(response.data?.results ?? []);
        }
      } catch (err) {
        if (!cancelled) {
          setError(extractApiError(err, 'Failed to load recent activity.'));
        }
      } finally {
        if (!cancelled) setIsLoading(false);
      }
    };

    fetchActivity();

    return () => {
      cancelled = true;
    };
  }, [projectId]);

  return (
    <section>
      <h2 className="mb-4 text-[15px] font-semibold text-zinc-900 dark:text-zinc-100">
        Recent Activity
      </h2>

      <ActivityFeed
        events={events}
        isLoading={isLoading}
        error={error}
        emptyText="No recent activity in this project yet."
      />
    </section>
  );
}
