# The flake's dev shell without going through git: `nix-shell --run '…'`.
#
# This repository uses SHA-256 object IDs, which Nix's libgit2 cannot read yet, so
# `nix develop` fails with "unknown object format 'sha256'". This file evaluates the
# same flake.nix with the same inputs pinned in flake.lock (fetched as tarballs and
# checked against their locked hashes), so both entry points give one environment.
let
  lock = builtins.fromJSON (builtins.readFile ./flake.lock);
  input = name:
    let locked = lock.nodes.${lock.nodes.root.inputs.${name}}.locked;
    in builtins.fetchTarball {
      url = "https://github.com/${locked.owner}/${locked.repo}/archive/${locked.rev}.tar.gz";
      sha256 = locked.narHash;
    };
  system = builtins.currentSystem;
  nixpkgsSrc = input "nixpkgs";
  nixpkgs = {
    outPath = nixpkgsSrc;
    legacyPackages.${system} = import nixpkgsSrc { inherit system; };
  };
  flake-utils.lib = import "${input "flake-utils"}/lib.nix" { defaultSystems = [ system ]; };
  outputs = (import ./flake.nix).outputs { self = { }; inherit nixpkgs flake-utils; };
in
outputs.devShells.${system}.default
