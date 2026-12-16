{
  description = "mcpguard-ha: permission and approval gateway between AI agents and Home Assistant";

  inputs = {
    nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";
    flake-utils.url = "github:numtide/flake-utils";
  };

  outputs = { self, nixpkgs, flake-utils }:
    flake-utils.lib.eachDefaultSystem (system:
      let
        pkgs = nixpkgs.legacyPackages.${system};
        lib = pkgs.lib;

        # Components whose Python dependencies must be importable. default_config
        # already lists its dependencies transitively (frontend, ssdp, dhcp, ...).
        haComponents = [ "default_config" "frontend" "mobile_app" "cloud" "mcp_server" ];

        haDev = pkgs.home-assistant.override { extraComponents = haComponents; };
        haPy = haDev.python3Packages;

        # ONE interpreter env for running HA *and* tests. Mixing HA's wrapped `hass`
        # with a separate env that also contains `homeassistant` (pulled in by
        # pytest-homeassistant-custom-component) let the bare module win and HA
        # booted into recovery mode without hass_frontend.
        py = haPy.python.buildEnv.override {
          extraLibs =
            [ haPy.homeassistant ]
            ++ lib.concatMap (c: haDev.getPackages c haPy) haComponents
            ++ [
              haPy.pytest
              haPy.pytest-asyncio
              haPy.pytest-homeassistant-custom-component
              haPy.hypothesis
              haPy.fonttools
              haPy.skia-pathops
            ];
          ignoreCollisions = true;
        };

        haSpike = pkgs.writeShellApplication {
          name = "ha-spike";
          runtimeInputs = [ py ];
          text = ''
            # Interactive local HA with the spike; state in ./spike/dev-config (gitignored).
            root="''${MCPGUARD_ROOT:-$PWD}"
            exec hass --skip-pip --config "$root/spike/dev-config" "$@"
          '';
        };

        spikeSmoke = pkgs.writeShellApplication {
          name = "spike-smoke";
          runtimeInputs = [ py pkgs.curl pkgs.jq pkgs.coreutils ];
          text = builtins.readFile ./spike/scripts/smoke.sh;
        };
      in
      {
        packages = {
          ha-env = py;
          ha-spike = haSpike;
          spike-smoke = spikeSmoke;
        };

        apps = {
          ha-spike = flake-utils.lib.mkApp { drv = haSpike; };
          spike-smoke = flake-utils.lib.mkApp { drv = spikeSmoke; };
        };

        devShells.default = pkgs.mkShell {
          packages = [
            py haSpike spikeSmoke
            pkgs.ruff pkgs.mypy pkgs.nodejs pkgs.curl pkgs.jq pkgs.shellcheck
            pkgs.imagemagick pkgs.chromium
          ];
          shellHook = ''
            echo "mcpguard-ha dev shell: HA $(hass --version 2>/dev/null || echo '?')"
            echo "  ha-spike      interactive local HA with the spike"
            echo "  spike-smoke   headless: boot HA, onboard via API, run probe.sh, save report"
            echo "  (cd spike && pytest)   in-process tests"
          '';
        };

        formatter = pkgs.nixpkgs-fmt;
      });
}
