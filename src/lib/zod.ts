import { z } from "zod";

// Zod otherwise probes for `new Function` when it builds an object schema. The
// probe is caught, but the Content-Security-Policy still reports it, filling
// /api/csp-report with violations that are not real. Schemas that reach the
// browser import `z` from here, so this runs before they are built.
z.config({ jitless: true });

export { z };
