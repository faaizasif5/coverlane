interface SamplePolicy {
  name: string;
  // Only if the certificate uses another name than the app.
  onTheForm?: string;
  from: string;
  until: string;
}

// The dates on the sample certificate with the expired policy.
export const EXPIRED_POLICY: SamplePolicy = {
  name: "General liability",
  from: "2025-03-01",
  until: "2026-02-28",
};
export const SAMPLE_POLICIES: SamplePolicy[] = [
  EXPIRED_POLICY,
  {
    name: "Auto liability",
    onTheForm: "Automobile liability",
    from: "2026-09-15",
    until: "2027-09-14",
  },
  { name: "Workers’ compensation", from: "2026-08-01", until: "2027-07-31" },
  { name: "Umbrella", from: "2026-07-01", until: "2027-06-30" },
];

/** The day that the samples are checked for. */
export const SAMPLE_DAY = "2026-12-01";
