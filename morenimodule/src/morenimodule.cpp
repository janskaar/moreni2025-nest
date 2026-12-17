/*
 * Derived from src/mymodule.cpp in the NEST extension module example
 * Copyright (C) 2004 The NEST Initiative
 *
 * Modified 2026-12-17: register only the Brian2-style Poisson generator.
 * SPDX-License-Identifier: GPL-2.0-or-later
 */

#include "brian2_poisson_generator.h"
#include "nest_extension_interface.h"

namespace moreni
{
class MoreniModule : public nest::NESTExtensionInterface
{
public:
  void initialize() override
  {
    nest::register_brian2_poisson_generator( "brian2_poisson_generator" );
  }
};
}

// NEST loads this object via the module's dynamic-library entry symbol.
// It must be defined in the global namespace.
moreni::MoreniModule morenimodule_LTX_module;
