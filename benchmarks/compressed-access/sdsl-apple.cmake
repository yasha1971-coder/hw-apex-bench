# SDSL 2.1.1's unused LOUDS tree translation unit has invalid member names in
# a template body that modern Clang diagnoses even when it is not instantiated.
# The FM-index uses csa_wt and does not include or link the LOUDS tree.
function(configure_sdsl_fm_sources)
    get_target_property(sources sdsl SOURCES)
    list(FILTER sources EXCLUDE REGEX "(^|/)louds_tree\\.cpp$")
    set_property(TARGET sdsl PROPERTY SOURCES "${sources}")
endfunction()

if(PROJECT_NAME STREQUAL "sdsl")
    cmake_language(DEFER CALL configure_sdsl_fm_sources)
endif()
