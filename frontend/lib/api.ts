export async function triggerEscalation(
  jobId: string,
  reason: string,
  setShowAlert: (show: boolean) => void,
): Promise<void> {
  const response = await fetch(
    `http://localhost:8000/api/v1/analysis/${jobId}/escalate`,
    {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'x-dev-user': 'member2-tester', // DEV_AUTH_BYPASS identity
        'x-dev-role': 'manager',
      },
      body: JSON.stringify({ reason }),
    },
  );

  if (!response.ok) {
    throw new Error(`Failed to escalate analysis: ${response.status}`);
  }

  setShowAlert(true);
}