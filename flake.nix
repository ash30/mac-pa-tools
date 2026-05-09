{
  description = "ash-pa — Agent tool monorepo";

  inputs = {
    nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";
    flake-utils.url = "github:numtide/flake-utils";
  };

  outputs = { self, nixpkgs, flake-utils }:
    flake-utils.lib.eachDefaultSystem (system:
      let
        pkgs = nixpkgs.legacyPackages.${system};
        python = pkgs.python312;

        # pyremindkit — Apple Reminders Python wrapper (macOS only)
        pyremindkit = python.pkgs.buildPythonPackage {
          pname = "pyremindkit";
          version = "0.1.2";
          pyproject = true;
          src = pkgs.fetchFromGitHub {
            owner = "namuan";
            repo = "pyremindkit";
            rev = "3e092e56c804d11339fcbd918ef647a9ef207f25";
            hash = "sha256-LHTcrQTb+ukvG2/NVzCtEc3tGx1ZtiTdMgN+IaqlDpI=";
          };
          build-system = with python.pkgs; [ setuptools wheel ];
          # PyObjC bridges — only meaningful on Darwin
          # Foundation is included transitively via pyobjc-framework-Cocoa
          dependencies = pkgs.lib.optionals pkgs.stdenv.isDarwin (
            with python.pkgs; [
              pyobjc-core
              pyobjc-framework-EventKit
            ]
          );
        };

        reminders-tool = python.pkgs.buildPythonApplication {
          pname = "reminders-tool";
          version = "0.1.0";
          pyproject = true;
          src = ./tools/reminders;
          build-system = with python.pkgs; [ setuptools ];
          dependencies = with python.pkgs; [
            typer
            rich
            pyremindkit
            pyobjc-core
            pyobjc-framework-EventKit
          ];
        };

      in
      {
        packages = {
          reminders = reminders-tool;
          default = reminders-tool;
        };

        devShells.default = pkgs.mkShell {
          packages = [
            pkgs.uv
            python
          ];
          shellHook = ''
            echo "ash-pa dev shell ready"
            echo "  uv sync              — install deps"
            echo "  uv run reminders     — run the CLI"
          '';
        };
      });
}
