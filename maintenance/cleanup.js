import { cleanup } from "../functions/_shared/cleanup.js";

export default {
  scheduled(_event, env, context) {
    context.waitUntil(
      cleanup(env).catch(error => {
        console.error("Scheduled conversation cleanup failed", error);
      }),
    );
  },
};
