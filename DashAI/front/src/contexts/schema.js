import React, { createContext, useContext, useState } from "react";
import PropTypes from "prop-types";

// Create the FormSchema context
const FormSchemaContext = createContext();

const fallbackContextValue = {
  formValues: {},
  setFormValues: () => {},
};

// Create the FormSchema provider
export const FormSchemaProvider = ({ children }) => {
  // Define the default values for the form
  const defaultValues = {
    // Add your default form values here
  };

  // Set up state to store the form values
  const [formValues, setFormValues] = useState(defaultValues);

  // Define any other functions or state variables you need

  // Create the context value object
  const contextValue = {
    formValues,
    setFormValues,

    // Add any other values or functions you want to expose to consumers
  };

  // Render the provider with the context value and children components
  return (
    <FormSchemaContext.Provider value={contextValue}>
      {children}
    </FormSchemaContext.Provider>
  );
};

FormSchemaProvider.propTypes = {
  children: PropTypes.node.isRequired,
};

// Custom hook to obtain the state
export const useFormSchemaStore = () => {
  const context = useContext(FormSchemaContext) || fallbackContextValue;
  const { formValues, setFormValues } = context;

  const handleUpdateSchema = (values, onSubmit) => {
    if (onSubmit) {
      onSubmit({ ...formValues, ...values });
    }
    setFormValues((prev) => ({ ...prev, ...values }));
  };

  return {
    formValues,
    setFormValues,
    handleUpdateSchema,
  };
};
