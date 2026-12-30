"""Search a selected screen region with Google Lens. Uses no AI provider."""

from newton.core.registry import ApiError, Module
from newton.desktop import lens


class LensModule(Module):
    id = "lens"
    title = "Google Lens search"
    description = "Drag a box on the screen and search it with Google Lens in your browser."
    order = 40

    def api(self):
        return {"search": self.search}

    def search(self):
        desktop = self.ctx.services.get("desktop")
        if not desktop:
            raise ApiError("Screen capture is only available in the desktop app.")
        desktop.lens_search()
        return True

    def shutdown(self):
        lens.cleanup()
