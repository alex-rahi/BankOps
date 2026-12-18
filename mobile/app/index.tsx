import { useRouter } from "expo-router";
import { useEffect } from "react";

import { useSession } from "../src/session";
import { Loading, Screen } from "../src/ui";

export default function Index() {
  const router = useRouter();
  const { ready, user } = useSession();
  useEffect(() => {
    if (!ready) return;
    router.replace(user ? "/home" : "/login");
  }, [ready, user, router]);
  return (
    <Screen>
      <Loading />
    </Screen>
  );
}
