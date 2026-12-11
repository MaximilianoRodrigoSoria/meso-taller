# -*- coding: utf-8 -*-
"""Los talleres: worktree por requerimiento, sha fijo, candado por recurso y cierre."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from meso_taller import talleres
from meso_taller.errores import ErrorTaller

from conftest import correr_git


def test_crear_abre_worktree_en_el_sha_y_rama_propia(repo, base):
    entrada = talleres.crear(base, repo, "req-uno")
    ruta = base / "req-uno" / "repo"
    assert entrada["ruta"] == str(ruta)
    assert ruta.is_dir()
    assert entrada["rama"] == "taller/req-uno"
    assert correr_git("rev-parse", "HEAD", cwd=ruta) == entrada["sha"]
    assert talleres.rama_existe(repo, "taller/req-uno")
    assert talleres.estado(base, "req-uno")["sha"] == entrada["sha"]


def test_crear_acepta_un_sha_que_no_es_el_ultimo(repo, base):
    primero = correr_git("rev-parse", "HEAD", cwd=repo)
    (repo / "otro.txt").write_text("dos\n", encoding="utf-8")
    correr_git("add", ".", cwd=repo)
    correr_git("commit", "-q", "-m", "segundo", cwd=repo)
    assert correr_git("rev-parse", "HEAD", cwd=repo) != primero
    entrada = talleres.crear(base, repo, "req-viejo", sha=primero)
    assert entrada["sha"] == primero
    assert correr_git("rev-parse", "HEAD", cwd=entrada["ruta"]) == primero


def test_dos_requerimientos_sobre_el_mismo_repo_no_se_pisan(repo, base):
    with ThreadPoolExecutor(max_workers=2) as piscina:
        uno, otro = list(piscina.map(
            lambda req: talleres.crear(base, repo, req), ["req-a", "req-b"]))
    assert uno["ruta"] != otro["ruta"]
    assert uno["rama"] != otro["rama"]
    assert (base / "req-a" / "repo" / "README.md").is_file()
    assert (base / "req-b" / "repo" / "README.md").is_file()
    assert correr_git("rev-parse", "HEAD", cwd=uno["ruta"]) == uno["sha"]
    assert correr_git("rev-parse", "HEAD", cwd=otro["ruta"]) == otro["sha"]


def _crear_o_codigo(base: Path, repo: Path) -> tuple[bool, str]:
    try:
        talleres.crear(base, repo, "req-unico")
    except ErrorTaller as exc:
        return False, exc.codigo
    return True, ""


def test_el_mismo_requerimiento_no_se_abre_dos_veces(repo, base):
    with ThreadPoolExecutor(max_workers=2) as piscina:
        resultados = list(piscina.map(lambda _: _crear_o_codigo(base, repo), range(2)))
    bien = [resultado for resultado in resultados if resultado[0]]
    mal = [resultado for resultado in resultados if not resultado[0]]
    assert len(bien) == 1, resultados
    assert len(mal) == 1
    assert mal[0][1] in ("recurso_ocupado", "requerimiento_ocupado")


def test_cerrar_saca_el_worktree_y_la_rama_si_se_pide(repo, base):
    talleres.crear(base, repo, "req-cerrar")
    cierre = talleres.cerrar(base, "req-cerrar", borrar_rama=True)
    assert cierre["cerrado"] is True
    assert not (base / "req-cerrar" / "repo").exists()
    assert not talleres.rama_existe(repo, "taller/req-cerrar")
    assert talleres.listar(base) == []


def test_cerrar_sin_borrar_rama_la_conserva(repo, base):
    talleres.crear(base, repo, "req-rama")
    talleres.cerrar(base, "req-rama")
    assert talleres.rama_existe(repo, "taller/req-rama")


def test_cerrar_un_taller_sucio_pide_forzar(repo, base):
    entrada = talleres.crear(base, repo, "req-sucio")
    ruta = Path(entrada["ruta"])
    (ruta / "pendiente.txt").write_text("sin commit\n", encoding="utf-8")
    with pytest.raises(ErrorTaller) as exc:
        talleres.cerrar(base, "req-sucio")
    assert exc.value.codigo == "taller_sucio"
    talleres.cerrar(base, "req-sucio", forzar=True)
    assert not ruta.exists()


def test_errores_claros(repo, base, tmp_path):
    with pytest.raises(ErrorTaller) as exc:
        talleres.crear(base, repo, "Con Mayúsculas")
    assert exc.value.codigo == "requerimiento_invalido"
    with pytest.raises(ErrorTaller) as exc:
        talleres.crear(base, tmp_path / "no-existe", "req-x")
    assert exc.value.codigo == "repo_no_existe"
    with pytest.raises(ErrorTaller) as exc:
        talleres.crear(base, repo, "req-sha", sha="no-existe")
    assert exc.value.codigo == "sha_no_existe"
    with pytest.raises(ErrorTaller) as exc:
        talleres.cerrar(base, "req-inexistente")
    assert exc.value.codigo == "no_existe"
    assert talleres.listar(base) == []


def test_crear_dos_veces_el_mismo_requerimiento(repo, base):
    talleres.crear(base, repo, "req-repetido")
    with pytest.raises(ErrorTaller) as exc:
        talleres.crear(base, repo, "req-repetido")
    assert exc.value.codigo == "requerimiento_ocupado"


def test_rama_existente_no_se_reutiliza(repo, base):
    correr_git("branch", "taller/req-rama", cwd=repo)
    with pytest.raises(ErrorTaller) as exc:
        talleres.crear(base, repo, "req-rama")
    assert exc.value.codigo == "rama_existente"


def test_el_registro_sobrevive_a_releer_la_base(repo, base):
    talleres.crear(base, repo, "req-persistente")
    otro = talleres.listar(base)
    assert [item["requerimiento"] for item in otro] == ["req-persistente"]
    assert otro[0]["existe"] is True
